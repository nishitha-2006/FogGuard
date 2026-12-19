import logging
from dataclasses import dataclass

import jwt
from fastapi import HTTPException
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWTError

from ..services.errors import ServiceUnavailable

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Principal:
    sub: str


class CognitoAuth:
    def __init__(self, issuer: str, client_id: str):
        self.issuer = issuer.rstrip("/")
        self.client_id = client_id
        self.keys = PyJWKClient(self.issuer + "/.well-known/jwks.json", timeout=4, lifespan=300)

    def decode(self, token: str, token_use: str) -> dict:
        if not token or len(token) > 8192:
            raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
        try:
            signing_key = self.keys.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token, signing_key.key, algorithms=["RS256"], issuer=self.issuer,
                audience=self.client_id if token_use == "id" else None,
                options={"require": ["exp", "iss", "sub", "token_use"], "verify_aud": token_use == "id"},
            )
            if claims["token_use"] != token_use:
                raise jwt.InvalidTokenError("Wrong Cognito token type")
            if token_use == "access" and (claims.get("client_id") != self.client_id or claims.get("aud") is not None):
                raise jwt.InvalidTokenError("Wrong application client or access-token audience")
            if claims["sub"] == self.client_id:
                raise jwt.InvalidTokenError("A user subject is required")
            return claims
        except PyJWKClientConnectionError as exc:
            LOG.warning("Cognito signing keys unavailable")
            raise ServiceUnavailable("identity_unavailable", "Sign-in verification is temporarily unavailable.") from exc
        except PyJWTError as exc:
            raise HTTPException(401, "Sign in again to continue.", headers={"WWW-Authenticate": "Bearer"}) from exc

    def authenticate(self, authorization: str | None) -> Principal:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer":
            raise HTTPException(401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"})
        return Principal(self.decode(token, "access")["sub"])

    def verified_email(self, principal: Principal, token: str | None) -> str:
        claims = self.decode(token or "", "id")
        email = claims.get("email")
        if claims["sub"] != principal.sub or claims.get("email_verified") is not True or not isinstance(email, str):
            raise HTTPException(403, "A verified email on the signed-in account is required for SNS email alerts.")
        return email
