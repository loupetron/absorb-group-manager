"""
Absorb LMS Integration API v2 client.

Authentication uses the token-based flow:
  1. POST /authenticate with username, password, and privateKey
  2. Every subsequent request sends:
       Authorization: {token}      (bare token, not "Bearer")
       x-api-key: {privateKey}
       x-api-version: 2

Base URLs (pick the one matching your portal's region):
  US: https://rest.myabsorb.com
  CA: https://rest.myabsorb.ca
  EU: https://rest.myabsorb.eu
  AU: https://rest.myabsorb.com.au
"""

import requests
from typing import Optional


BASE_URLS = {
    "us": "https://rest.myabsorb.com",
    "ca": "https://rest.myabsorb.ca",
    "eu": "https://rest.myabsorb.eu",
    "au": "https://rest.myabsorb.com.au",
}


class AbsorbClient:
    def __init__(
        self,
        username: str,
        password: str,
        private_key: str,
        region: str = "us",
    ):
        """
        Args:
            username:    Admin username for the portal.
            password:    Admin password.
            private_key: REST API private key GUID (Portal Settings -> Rest API Private Key).
            region:      One of "us", "ca", "eu", "au". Defaults to "us".
        """
        if region not in BASE_URLS:
            raise ValueError(f"region must be one of {list(BASE_URLS)}")
        self.base_url = BASE_URLS[region]
        self.private_key = private_key
        self._token: Optional[str] = None

        self._authenticate(username, password)

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _authenticate(self, username: str, password: str) -> None:
        """Obtain an auth token (valid for 4 hours)."""
        url = f"{self.base_url}/authenticate"
        payload = {
            "username": username,
            "password": password,
            "privateKey": self.private_key,
        }
        response = requests.post(url, json=payload)
        response.raise_for_status()
        # The endpoint returns the token as a bare JSON string.
        self._token = response.json()

    def _headers(self) -> dict:
        return {
            "Authorization": self._token,
            "x-api-key": self.private_key,
            "x-api-version": "2",
            "Content-Type": "application/json",
        }

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------

    def get_users(
        self,
        filter: Optional[str] = None,
        sort: Optional[str] = None,
        offset: int = 0,
        limit: int = 100,
    ) -> list[dict]:
        """
        Return a list of users.

        Args:
            filter: OData filter string, e.g. "emailAddress eq 'user@example.com'"
                    or "startswith(lastName,'Smith')"
            sort:   Comma-separated sort fields, prefix with '-' for descending,
                    e.g. "lastName,-dateAdded"
            offset: Page offset (number of pages, not items).
            limit:  Max items to return (max 1000).
        """
        params: dict = {"_offset": offset, "_limit": limit}
        if filter:
            params["_filter"] = filter
        if sort:
            params["_sort"] = sort

        response = requests.get(
            f"{self.base_url}/users",
            headers=self._headers(),
            params=params,
        )
        response.raise_for_status()
        return response.json().get("users", [])

    def get_user_by_id(self, user_id: str) -> dict:
        """Return a single user by their GUID."""
        response = requests.get(
            f"{self.base_url}/users/{user_id}",
            headers=self._headers(),
        )
        response.raise_for_status()
        return response.json()

    def get_user_by_email(self, email: str) -> Optional[dict]:
        """Return the first user matching the given email address, or None."""
        users = self.get_users(filter=f"emailAddress eq '{email}'", limit=1)
        return users[0] if users else None

    # ------------------------------------------------------------------
    # Groups
    # ------------------------------------------------------------------

    def get_groups(
        self,
        filter: Optional[str] = None,
        sort: Optional[str] = None,
        offset: int = 0,
        limit: int = 100,
    ) -> list[dict]:
        """
        Return a list of groups.

        Args:
            filter: OData filter string, e.g. "name eq 'Onboarding'"
            sort:   Comma-separated sort fields (prefix with '-' for descending).
            offset: Page offset.
            limit:  Max items per page.
        """
        params: dict = {"_offset": offset, "_limit": limit}
        if filter:
            params["_filter"] = filter
        if sort:
            params["_sort"] = sort

        response = requests.get(
            f"{self.base_url}/groups",
            headers=self._headers(),
            params=params,
        )
        response.raise_for_status()
        return response.json().get("groups", [])

    def get_group_by_id(self, group_id: str) -> dict:
        """
        Return a single group by its GUID.

        The returned object includes a `userIds` list (max 50,000 entries).
        If the group has more than 50,000 members, the sentinel GUID
        "00000000-0000-0000-0000-000000000000" is appended to signal truncation.
        """
        response = requests.get(
            f"{self.base_url}/groups/{group_id}",
            headers=self._headers(),
        )
        response.raise_for_status()
        return response.json()

    def get_group_by_name(self, name: str) -> Optional[dict]:
        """Return the first group whose name matches exactly (case-insensitive), or None."""
        offset = 0
        limit = 200
        while True:
            groups = self.get_groups(offset=offset, limit=limit)
            if not groups:
                return None
            for group in groups:
                if group.get("name", "").lower() == name.lower():
                    return group
            if len(groups) < limit:
                return None
            offset += limit

    # ------------------------------------------------------------------
    # Group membership
    # ------------------------------------------------------------------

    def assign_users_to_group(self, group_id: str, user_ids: list[str]) -> None:
        """
        Add one or more users to a group.

        Uses the dedicated POST /groups/{id}/users/assign endpoint — does not
        require reading the existing membership first.

        Args:
            group_id: GUID of the target group.
            user_ids: List of user GUIDs to add.
        """
        response = requests.post(
            f"{self.base_url}/groups/{group_id}/users/assign",
            headers=self._headers(),
            json={"userIds": user_ids},
        )
        response.raise_for_status()

    def unassign_users_from_group(self, group_id: str, user_ids: list[str]) -> None:
        """
        Remove one or more users from a group.

        Args:
            group_id: GUID of the target group.
            user_ids: List of user GUIDs to remove.
        """
        response = requests.post(
            f"{self.base_url}/groups/{group_id}/users/unassign",
            headers=self._headers(),
            json={"userIds": user_ids},
        )
        response.raise_for_status()
