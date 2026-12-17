import os
import logging
from google_auth_oauthlib.flow import Flow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

logger = logging.getLogger("app.services.google_service")

# Scopes for user identity
SCOPES = [
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/userinfo.profile',
    'openid'
]

class GoogleService:
    def __init__(self):
        # Default (Web) Credentials
        self.web_client_id = os.getenv("GOOGLE_CLIENT_ID")
        self.web_client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
        
        # Mobile Credentials (if different from Web)
        self.mobile_client_id = os.getenv("MOBILE_GOOGLE_CLIENT_ID") or self.web_client_id
        self.mobile_client_secret = os.getenv("MOBILE_GOOGLE_CLIENT_SECRET") or self.web_client_secret
        
        self.redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/auth/google/callback")

    def get_auth_url(self, state=None):
        """
        Generates a Google OAuth authorization URL.
        """
        # The client_id and client_secret are now explicitly web_client_id and web_client_secret
        # The check for client_id/secret is removed as it was using non-existent self.client_id
        # and the flow will raise an error if they are missing.
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": self.web_client_id,
                    "client_secret": self.web_client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=SCOPES,
            state=state
        )
        flow.redirect_uri = self.redirect_uri
        
        # access_type='offline' is critical for getting a refresh token
        authorization_url, final_state = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            prompt='consent'
        )
        return authorization_url, final_state

    def get_credentials_from_code(self, code):
        """
        Exchanges an authorization code for Google credentials (Web Flow).
        """
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": self.web_client_id,
                    "client_secret": self.web_client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=SCOPES
        )
        flow.redirect_uri = self.redirect_uri
        
        # Suppress strict scope verification by relaxing env vars
        os.environ['OAUTHLIB_RELAX_TOKEN_SCOPE'] = '1'
        os.environ['OAUTHLIB_IGNORE_MAC_MISMATCH'] = '1'
        
        flow.fetch_token(code=code)
        return flow.credentials

    def exchange_server_auth_code(self, code):
        """
        Exchanges a server_auth_code (from mobile) for credentials.
        """
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": self.mobile_client_id,
                    "client_secret": self.mobile_client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                }
            },
            scopes=SCOPES
        )
        # For serverAuthCode exchange from mobile, redirect_uri should be an empty string
        # for many mobile OAuth configurations using a Web Client ID.
        flow.redirect_uri = '' 
        
        # Suppress strict scope verification by relaxing env vars
        os.environ['OAUTHLIB_RELAX_TOKEN_SCOPE'] = '1'
        os.environ['OAUTHLIB_IGNORE_MAC_MISMATCH'] = '1'
        
        flow.fetch_token(code=code)
        return flow.credentials

google_service = GoogleService()
