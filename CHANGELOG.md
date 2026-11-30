# Changelog

This is a development history, not a claim that every feature has been fully validated on Xbox hardware.

## v0.6 — LaunchBox indexing and fallback controls
- Added persistent, partitioned LaunchBox JSONL indexes (`lbidx06`).
- Added separate artwork and metadata fallback flags.
- Added a retry-incomplete-games menu operation and improved results reporting.
- Reused the Libretro-identified title for LaunchBox matching.
- **Known issue:** initial index construction can take hours; progress percentage may be stuck at zero.

## v0.5 — Original artwork preservation
- Disabled PNG-to-JPEG conversion by default; original images are kept.
- Corrected validation for PNG content stored with `.jpg` extensions.
- Replaced bulk conversion with per-system artwork restoration.
- Atari 2600 restoration and scraping reported successful on original Xbox hardware.

## v0.4 — Diagnostics and safeguards
- Added immediate diagnostic logging, memory checks, optional conversion, batch and delay controls, download limits, and checkpointing.
- **Regression corrected in v0.5:** slow, lossy software image conversion.

## v0.3 — Matching and artwork fallback
- Improved Libretro ROM matching and GitHub thumbnail fallback.

## v0.2 and earlier
- Introduced credential-free Libretro and LaunchBox sources alongside an experimental ScreenScraper client.
- Initial controller-operated XBMC dialogs and scraper configuration.
