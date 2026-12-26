#!/usr/bin/env python3
"""Contract checks for the user-profiling and live-preview intake doctrine."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "skills/references/user-profiling-and-intake-contract.md"
WIRED_SURFACES = [
    ROOT / "skills/008-sg-customer/SKILL.md",
    ROOT / "skills/008-sg-customer/references/onboarding-playbook.md",
    ROOT / "skills/006-sg-design/references/design-reference-index.md",
    ROOT / "skills/009-sg-marketing/references/gtm-audit-playbook.md",
    ROOT / "skills/009-sg-marketing/references/market-study-playbook.md",
    ROOT / "shipglows_data/technical/product-behavior-intelligence.md",
]


def read(path: Path) -> str:
    assert path.is_file(), f"missing: {path}"
    return path.read_text(encoding="utf-8")


def main() -> None:
    text = read(CONTRACT)
    for marker in (
        "Show, Don't Just Ask",
        "hover, keyboard focus, and selection",
        "Where To Profile Beyond Onboarding",
        "intake:<intakeId>:view",
        "intake:<intakeId>:choice:<stepId>.<optionId>",
        "intake:<intakeId>:complete",
        "intake:<intakeId>:skip",
        "below 10 distinct visitors",
        "never free text",
        "Claiire",
        "OnboardingProfilePage",
        "@shipglows/astro-onboarding",
        "ProfileIntakesPanel",
        "recommendedTags",
        "QuizHandoffContext",
    ):
        assert marker in text, f"missing contract marker: {marker}"

    for surface in WIRED_SURFACES:
        surface_text = read(surface)
        assert "user-profiling-and-intake-contract.md" in surface_text, (
            f"missing pointer in {surface.relative_to(ROOT)}"
        )

    onboarding_pb = read(ROOT / "skills/008-sg-customer/references/onboarding-playbook.md")
    assert "User profile & tailoring:" in onboarding_pb
    gtm_pb = read(ROOT / "skills/009-sg-marketing/references/gtm-audit-playbook.md")
    assert "profileIntakes" in gtm_pb
    pbi = read(ROOT / "shipglows_data/technical/product-behavior-intelligence.md")
    assert "user_profile_intent" in pbi

    print("PASS: user-profiling and intake contract + 6 wired surfaces")


if __name__ == "__main__":
    main()
