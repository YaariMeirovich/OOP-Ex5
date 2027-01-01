"""A public repository on GitHub: found in a line of text, and downloaded as a ZIP."""
import re
import zipfile
from typing import NamedTuple
from urllib.parse import quote, unquote

import httpx

from backend.services import uploads

MAX_REPOSITORY = uploads.MAX_UPLOAD
LINK = re.compile(r"(?<![\w.-])(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)"
                  r"([a-z0-9][a-z0-9-]{0,38})/([\w.-]{1,100})(?:/tree/([^\s?#<>]{1,400}))?", re.ASCII | re.IGNORECASE)
NO_ANSWER = "GitHub did not answer. Import the file again in a few minutes"


class Unavailable(Exception):
    """A repository that cannot be used, with words for the lecturer."""


class Repository(NamedTuple):
    owner: str
    name: str
    branch: str = ""  # empty: the main one

    @classmethod
    def in_cells(cls, cells: list[str]) -> "Repository | None":
        """The first link to GitHub."""
        for cell in cells:
            if match := LINK.search(cell):
                name, branch = re.sub(r"\.git$", "", match[2].rstrip(".")), unquote(match[3] or "").strip("/.,;)")
                if name.strip(".") and ".." not in branch and branch.isprintable():
                    return cls(match[1], name, branch)
        return None

    @property
    def link(self) -> str:
        return f"{self.owner}/{self.name}"

    @property
    def references(self) -> list[str]:
        """A link to a folder looks like a branch with a slash, so the first part alone is tried too."""
        if not self.branch:
            return ["HEAD"]
        return list(
            dict.fromkeys([f"refs/heads/{self.branch}", f"refs/heads/{self.branch.split('/')[0]}", f"refs/tags/{self.branch}"])
        )

    def download(self, target):
        """Writes the files of the newest commit as a ZIP. The address is always built here, so no other site is ever asked."""
        with httpx.Client(timeout=httpx.Timeout(60, connect=15), follow_redirects=False) as client:
            try:
                found = any(self._fetch(client, reference, target) for reference in self.references)
            except httpx.HTTPError:
                raise Unavailable(NO_ANSWER) from None
        if not found:
            raise Unavailable("The repository was not found. It may be private, or the link is wrong")
        target.seek(0)
        if not zipfile.is_zipfile(target):
            raise Unavailable(NO_ANSWER)

    def _fetch(self, client: httpx.Client, reference: str, target) -> bool:
        """False when the repository has no such branch or tag."""
        address = f"https://codeload.github.com/{quote(self.owner)}/{quote(self.name)}/zip/{quote(reference)}"
        with client.stream("GET", address) as answer:
            if answer.status_code == 404:
                return False
            if answer.status_code != 200:
                raise Unavailable(NO_ANSWER)
            size = 0
            for part in answer.iter_bytes():
                size += len(part)
                if size > MAX_REPOSITORY:
                    raise Unavailable("The repository is larger than 50 MB")
                target.write(part)
        return True
