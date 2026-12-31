"""MkDocs hook of the documentation site, entered under `hooks` in docs/mkdocs.yml. The Markdown files serve two readers:
a repository's file view, which shows them as they are, and the site, which has a menu and does not hold every file.

- The build runs the check of docs_navigation.py; a missing or stale block is a warning, and `--strict` fails on it.
- The navigation lines inside the pages stay out of the site.
- A relative link to a file or folder that is in the repository and not on the site leads to the repository on GitHub:
  <repo_url>/blob/main/<path>, tree/ for a folder. A link to something that does not exist stays a warning, so
  `--strict` fails; MkDocs itself only mentions such a link when its target has no file extension.
- An anchor stands in the pages the way GitLab and GitHub name a heading. The site's anchors are ASCII and never hold two
  hyphens in a row, so an umlaut and a doubled hyphen go: #14--für becomes #14-fur.

Pictures are left to MkDocs: one that the site does not hold cannot be shown there.
"""

import logging
import posixpath
import re
import unicodedata
import urllib.parse
from pathlib import Path

import docs_navigation  # beside this file; MkDocs puts the hook's folder on the path while it loads it
from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor
from mkdocs.structure.pages import AMP_SUBSTITUTE

log = logging.getLogger("mkdocs.hooks.docs_hook")  # below "mkdocs", so that --strict counts the warnings
BRANCH = "main"


def on_config(config, **_):
    config.markdown_extensions.append(RepositoryLinks())
    return config


def on_pre_build(config, **_):
    for problem in docs_navigation.problems(Path(config.docs_dir)):
        log.warning("%s (python3 tools/docs_navigation.py writes the blocks)", problem)


def on_page_markdown(markdown, page, **_):
    try:
        return docs_navigation.without_navigation(markdown, page.file.src_uri)
    except docs_navigation.Unusable as error:
        log.warning("%s", error)
        return markdown


class RepositoryLinks(Extension):
    def extendMarkdown(self, md):  # the name Python-Markdown calls
        # After the inline patterns (20), which build the links, and before "relpath" (0), with which MkDocs checks them.
        md.treeprocessors.register(LinkTargets(md), "repository_links", 5)


class LinkTargets(Treeprocessor):
    """Works on the parsed page and not on its text: a link in a code block is none, one around a picture is one."""

    def run(self, root):
        # MkDocs' own processor knows the page and the files of the site. A page event would be too late:
        # enumerate-headings renders the chapters once before the first one.
        site = self.md.treeprocessors["relpath"]
        for element in root.iter("a"):
            if element.get("href"):
                element.set("href", target(element.get("href"), site.file.src_uri, site.files, site.config))


def target(url, page, files, config):
    """The address the site uses for a link of the page; unchanged when MkDocs can resolve or must report it."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme or parts.netloc or url.startswith(("/", "\\")) or AMP_SUBSTITUTE in url:
        return url
    anchor = unicodedata.normalize("NFKD", urllib.parse.unquote(parts.fragment)).encode("ascii", "ignore").decode()
    anchor = re.sub("-+", "-", anchor)
    if not parts.path:
        return parts._replace(fragment=anchor).geturl()
    path = urllib.parse.unquote(parts.path)
    under_docs = posixpath.normpath(posixpath.join(posixpath.dirname(page), path))

    def on_site(name):
        file = files.get_file_from_path(name)
        return file is not None and not file.inclusion.is_excluded()

    if on_site(under_docs):
        return parts._replace(fragment=anchor).geturl()
    docs = Path(config.docs_dir)
    in_repository = posixpath.normpath(posixpath.join(docs.name, under_docs))
    outside = in_repository == ".." or in_repository.startswith("../")
    here = docs.parent / in_repository
    if not outside and here.is_dir():
        for name in ("index.md", "README.md"):  # a folder with a page of its own is that page
            if on_site(posixpath.normpath(posixpath.join(under_docs, name))):
                return parts._replace(path=posixpath.join(parts.path, name), fragment=anchor).geturl()
    if not outside and here.exists():
        kind = "tree" if here.is_dir() else "blob"
        place = posixpath.normpath(f"{kind}/{BRANCH}/{urllib.parse.quote(in_repository)}")  # the repository itself is "."
        return f"{config.repo_url.rstrip('/')}/{place}" + urllib.parse.urlunsplit(("", "", "", parts.query, parts.fragment))
    if not posixpath.splitext(path)[1]:
        log.warning("Doc file '%s' contains a link '%s', but there is no such file or folder in the repository.", page, url)
    return url
