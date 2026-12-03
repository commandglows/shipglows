#!/usr/bin/env python3
"""Unit tests for stdlib ATX section parsing and targeting."""

import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.markdown_sections import (
    SectionAmbiguous,
    SectionNotFound,
    estimate_tokens,
    file_sha256,
    find_section,
    parse_sections,
    section_text,
    split_frontmatter,
    text_sha256,
)


GUIDE = (
    "---\n"
    "artifact: contract\n"
    "# not a heading inside frontmatter\n"
    "---\n"
    "# Guide\n"
    "Intro.\n"
    "## Setup\n"
    "Setup body.\n"
    "### Windows\n"
    "Windows body.\n"
    "## Dépendances\n"
    "Deps body.\n"
    "# Appendix\n"
    "Appendix body.\n"
)


class SplitFrontmatterTests(unittest.TestCase):
    def test_frontmatter_is_split_with_delimiters_and_rest_preserved(self) -> None:
        frontmatter, rest = split_frontmatter(GUIDE)
        self.assertEqual(frontmatter, "---\nartifact: contract\n# not a heading inside frontmatter\n---\n")
        self.assertEqual(frontmatter + rest, GUIDE)
        self.assertTrue(rest.startswith("# Guide\n"))

    def test_text_without_closing_delimiter_has_no_frontmatter(self) -> None:
        text = "---\n# Heading\nbody\n"
        self.assertEqual(split_frontmatter(text), ("", text))

    def test_text_without_leading_delimiter_has_no_frontmatter(self) -> None:
        text = "# Heading\n---\nbody\n"
        self.assertEqual(split_frontmatter(text), ("", text))

    def test_frontmatter_lines_are_not_parsed_as_headings(self) -> None:
        titles = [section.title for section in parse_sections(GUIDE)]
        self.assertNotIn("not a heading inside frontmatter", titles)
        self.assertEqual(titles, ["Guide", "Setup", "Windows", "Dépendances", "Appendix"])


class FencedCodeTests(unittest.TestCase):
    def test_backtick_and_tilde_fences_hide_headings(self) -> None:
        text = (
            "# Real\n"
            "```\n"
            "# hidden backtick\n"
            "```\n"
            "~~~bash\n"
            "## hidden tilde\n"
            "~~~\n"
            "## Visible\n"
        )
        self.assertEqual([section.title for section in parse_sections(text)], ["Real", "Visible"])

    def test_closing_fence_must_match_character_and_be_at_least_as_long(self) -> None:
        text = (
            "````\n"
            "```\n"
            "# still inside\n"
            "~~~~\n"
            "# still inside too\n"
            "````\n"
            "# After\n"
        )
        self.assertEqual([section.title for section in parse_sections(text)], ["After"])

    def test_indented_fence_up_to_three_spaces_is_still_a_fence(self) -> None:
        text = "   ```\n# hidden\n   ```\n# Shown\n"
        self.assertEqual([section.title for section in parse_sections(text)], ["Shown"])


class RangeTests(unittest.TestCase):
    def test_level_two_range_includes_children_and_stops_at_next_level_two_or_one(self) -> None:
        sections = {section.title: section for section in parse_sections(GUIDE)}
        text = GUIDE
        setup_text = section_text(text, sections["Setup"])
        self.assertIn("### Windows", setup_text)
        self.assertIn("Windows body.", setup_text)
        self.assertNotIn("Deps body.", setup_text)
        self.assertNotIn("Appendix", setup_text)
        self.assertEqual(sections["Windows"].path, ("guide", "setup", "windows"))

    def test_level_one_range_runs_to_next_level_one(self) -> None:
        sections = {section.title: section for section in parse_sections(GUIDE)}
        guide_text = section_text(GUIDE, sections["Guide"])
        self.assertIn("Deps body.", guide_text)
        self.assertNotIn("Appendix body.", guide_text)
        appendix = section_text(GUIDE, sections["Appendix"])
        self.assertEqual(appendix, "# Appendix\nAppendix body.\n")

    def test_line_indexes_are_relative_to_full_text_including_frontmatter(self) -> None:
        lines = GUIDE.splitlines(keepends=True)
        section = {s.title: s for s in parse_sections(GUIDE)}["Setup"]
        self.assertEqual(lines[section.start], "## Setup\n")


class SlugAndPathTests(unittest.TestCase):
    def test_duplicate_titles_get_numbered_slugs_in_document_order(self) -> None:
        text = "## Notes\na\n## Notes\nb\n## Notes\nc\n"
        slugs = [section.slug for section in parse_sections(text)]
        self.assertEqual(slugs, ["notes", "notes-2", "notes-3"])

    def test_closing_hashes_and_empty_titles_are_handled(self) -> None:
        text = "## Closed ##\nx\n## #\ny\n#\nz\n"
        sections = parse_sections(text)
        self.assertEqual([(s.title, s.slug) for s in sections], [("Closed", "closed")])

    def test_path_match_selects_child_by_parent_child_path(self) -> None:
        text = "# Install\n## Setup\nA\n## Windows\nB\n# Other\n## Setup\nC\n"
        sections = parse_sections(text)
        matched = find_section(sections, "other/setup-2")
        self.assertEqual(matched.path, ("other", "setup-2"))
        self.assertEqual(section_text(text, matched), "## Setup\nC\n")
        self.assertEqual(find_section(sections, "install/setup").start, 1)

    def test_suffix_path_matches_when_unique(self) -> None:
        sections = parse_sections(GUIDE)
        self.assertEqual(find_section(sections, "setup/windows").slug, "windows")


class FindSectionTests(unittest.TestCase):
    def test_accent_and_case_insensitive_title_match(self) -> None:
        sections = parse_sections(GUIDE)
        self.assertEqual(find_section(sections, "dependances").title, "Dépendances")
        self.assertEqual(find_section(sections, "DÉPENDANCES").title, "Dépendances")

    def test_leading_hashes_and_spaces_in_query_are_ignored(self) -> None:
        sections = parse_sections(GUIDE)
        self.assertEqual(find_section(sections, "  ## Windows ").slug, "windows")

    def test_substring_match_is_used_when_no_earlier_stage_matches(self) -> None:
        sections = parse_sections(GUIDE)
        self.assertEqual(find_section(sections, "pendances").title, "Dépendances")

    def test_ambiguous_query_reports_candidate_paths(self) -> None:
        text = "## Release notes\na\n## Release notes archive\nb\n"
        sections = parse_sections(text)
        with self.assertRaises(SectionAmbiguous) as raised:
            find_section(sections, "release")
        self.assertEqual(raised.exception.code, "sectionAmbiguous")
        self.assertEqual(raised.exception.query, "release")
        self.assertEqual(raised.exception.candidates, ["release-notes", "release-notes-archive"])

    def test_not_found_reports_all_section_paths(self) -> None:
        sections = parse_sections(GUIDE)
        with self.assertRaises(SectionNotFound) as raised:
            find_section(sections, "nope")
        self.assertEqual(raised.exception.code, "sectionNotFound")
        self.assertEqual(raised.exception.query, "nope")
        self.assertIn("guide/setup/windows", raised.exception.candidates)
        self.assertEqual(len(raised.exception.candidates), len(sections))


class HashingAndTokenTests(unittest.TestCase):
    def test_crlf_text_keeps_line_endings_and_hashes_like_lf(self) -> None:
        lf = "# Title\nbody one\n## Child\nbody two\n"
        crlf = lf.replace("\n", "\r\n")
        sections_crlf = parse_sections(crlf)
        sections_lf = parse_sections(lf)
        self.assertEqual([s.slug for s in sections_crlf], [s.slug for s in sections_lf])
        child = find_section(sections_crlf, "child")
        self.assertEqual(section_text(crlf, child), "## Child\r\nbody two\r\n")
        self.assertEqual(text_sha256(section_text(crlf, child)), text_sha256(section_text(lf, child)))
        self.assertEqual(text_sha256(crlf), text_sha256(lf))

    def test_text_sha256_only_normalizes_crlf(self) -> None:
        self.assertNotEqual(text_sha256("a\rb"), text_sha256("a\nb"))
        self.assertEqual(text_sha256("a\r\nb"), hashlib.sha256(b"a\nb").hexdigest())

    def test_file_sha256_hashes_raw_bytes_without_newline_normalization(self) -> None:
        raw = "# Title\r\nbody\r\n".encode("utf-8")
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.md"
            path.write_bytes(raw)
            self.assertEqual(file_sha256(path), hashlib.sha256(raw).hexdigest())
            self.assertNotEqual(file_sha256(path), hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest())

    def test_estimate_tokens_matches_resolver_formula(self) -> None:
        self.assertEqual(estimate_tokens(""), 1)
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens("abcde"), 2)


if __name__ == "__main__":
    unittest.main()
