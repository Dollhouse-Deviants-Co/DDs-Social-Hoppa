"""X (Twitter) OAuth 2.0 Authorization Code + PKCE connect flow.

Migrated from Social-Hoppa-2's twitter_routes.py — the one real product asset
in the old repos — with the audit's flags fixed:
- NO dummy/demo user fallback: the callback requires a logged-in Hoppa' user
  and returns 401 otherwise (the old code auto-created demo@example.com with
  password_hash='dummy' — an account-takeover-shaped hole).
- Tokens are stored through SocialAccount's encrypting properties, so only
  Fernet ciphertext ever reaches the database.
"""
import base64
import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import requests
from flask import Blueprint, jsonify, redirect, request, session

from ..auth import current_user
from ..extensions import db
from ..models import SocialAccount

twitter_bp = Blueprint("twitter", __name__)

AUTH_URL = "https://twitter.com/i/oauth2/authorize"
TOKEN_URL = "https://api.twitter.com/2/oauth2/token"
USER_INFO_URL = "https://api.twitter.com/2/users/me"

# 'offline.access' is required for refresh tokens.
SCOPES = "tweet.read tweet.write users.read offline.access"


def generate_pkce_pair():
    """Generate a code verifier and its S256 code challenge for PKCE."""
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode("ascii")).digest()
    ).decode("ascii").replace("=", "")
    return code_verifier, code_challenge


@twitter_bp.route("/auth/twitter/login")
def initiate_twitter_auth():
    """Initiate the OAuth 2.0 Authorization Code Flow with PKCE."""
    if current_user() is None:
        return jsonify({"error": "Log in to your Hoppa' account first."}), 401

    client_id = os.environ.get("TWITTER_CLIENT_ID")
    redirect_uri = os.environ.get("TWITTER_REDIRECT_URI")
    if not client_id or not redirect_uri:
        return jsonify({"error": "Twitter credentials not configured in environment variables."}), 500

    code_verifier, code_challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(16)

    session["twitter_oauth_state"] = state
    session["twitter_oauth_code_verifier"] = code_verifier

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": SCOPES,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return redirect(f"{AUTH_URL}?{urlencode(params)}")


@twitter_bp.route("/auth/twitter/callback")
def twitter_callback():
    """Handle the callback, exchange the code for tokens, and store them encrypted."""
    user = current_user()
    if user is None:
        # Fixed on consolidation: no demo-user fallback. Ever.
        return jsonify({"error": "Log in to your Hoppa' account first."}), 401

    error = request.args.get("error")
    if error:
        return jsonify({"error": f"Twitter OAuth error: {error}"}), 400

    state = request.args.get("state")
    code = request.args.get("code")

    if state != session.get("twitter_oauth_state"):
        return jsonify({"error": "Invalid OAuth state."}), 400

    code_verifier = session.get("twitter_oauth_code_verifier")
    client_id = os.environ.get("TWITTER_CLIENT_ID")
    client_secret = os.environ.get("TWITTER_CLIENT_SECRET")
    redirect_uri = os.environ.get("TWITTER_REDIRECT_URI")

    token_data = {
        "code": code,
        "grant_type": "authorization_code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
    }
    auth_header = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    headers = {
        "Authorization": f"Basic {auth_header}",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    response = requests.post(TOKEN_URL, data=token_data, headers=headers)
    if not response.ok:
        return jsonify({"error": "Failed to exchange code for token", "details": response.text}), 400

    tokens = response.json()

    user_response = requests.get(
        USER_INFO_URL, headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    if not user_response.ok:
        return jsonify({"error": "Failed to fetch user info", "details": user_response.text}), 400

    twitter_id = user_response.json().get("data", {}).get("id")

    connection = SocialAccount.query.filter_by(
        user_id=user.id, platform="twitter", platform_user_id=twitter_id
    ).first()
    if connection is None:
        connection = SocialAccount(user_id=user.id, platform="twitter", platform_user_id=twitter_id)
        db.session.add(connection)

    # Properties encrypt before storage — the DB only sees ciphertext.
    connection.access_token = tokens.get("access_token")
    connection.refresh_token = tokens.get("refresh_token")
    connection.scopes = tokens.get("scope")
    connection.status = "connected"
    expires_in = tokens.get("expires_in", 7200)
    connection.expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    db.session.commit()

    session.pop("twitter_oauth_state", None)
    session.pop("twitter_oauth_code_verifier", None)

    return jsonify({
        "message": "Twitter account connected successfully!",
        "twitter_id": twitter_id,
        "platform": "twitter",
    })
