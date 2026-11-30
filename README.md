# XBMC-Emustation Game Scraper

**Experimental, controller-operated game artwork and metadata scraper for XBMC-Emustation on the original Microsoft Xbox.**

> **Development preview — v0.6.** Tested on an original Xbox for selected Libretro artwork scraping and restoration workflows; not a production release. Development and hardware testing are ongoing.

This is an **unofficial companion project**, not affiliated with Microsoft, XBMC-Emustation, Rocky5, Libretro, LaunchBox, or ScreenScraper.

## Why this exists

The original Xbox has limited RAM and CPU resources, and managing emulator artwork from an external PC can be cumbersome. This project aims to let users identify ROMs, download box art, screenshots, logos, and game metadata **directly on the Xbox**, using XBMC's controller-operated interface. No always-on PC, proxy or separate server is required when the Xbox can establish HTTPS connections to the selected provider.

## Current features

- Runs as an XBMC Python script with native selection, settings, progress and results dialogs.
- Identifies many Libretro-supported ROMs using DAT files and CRC32 matching, with filename/serial fallbacks.
- Retrieves available original-resolution artwork without mandatory image conversion.
- Downloads artwork to XBMC-Emustation media folders; supports box art, 3D art, screenshots, logos, mixed images and videos where provided.
- Supports Libretro, LaunchBox and an **experimental ScreenScraper client**.
- Configurable primary provider, fallback behavior, media types, overwrite behavior, batching, delays and low-memory threshold.
- Restores original artwork for a selected system and retries incomplete games.
- Maintains local databases, logs and interruption checkpoints.

**Provider status:** Libretro is the best-tested provider in this project. LaunchBox v0.6 has a persistent disk-based index, but its first build can take hours on original Xbox hardware and has not been fully hardware-validated. ScreenScraper API support is preliminary and requires approved developer credentials and a ScreenScraper user account; integration is not yet validated live.

## Installation (development preview)

1. Have a working installation of **XBMC-Emustation on an original Xbox** with network access and ROM folders configured.
2. Copy `default.py`, `providers.py`, `artwork.py`, and `lbindex.py` to `Q:\scripts\Game Scraper\`.
3. Delete old compiled `.pyo`/`.pyc` files for these modules, if present.
4. Preserve any existing `settings.json` and `cache\` when upgrading.
5. Launch **Game Scraper** from XBMC's scripts menu. The scraper can also add a dashboard favourite from its own menu.
6. Configure the desired media types, provider and fallback settings. **Keep PNG conversion disabled** unless intentionally testing it.

The script expects the XBMC-Emustation directory layout and does not include or modify game ROMs. Your paths can differ depending on how XBMC maps `Q:`.

## Provider configuration

| Provider | Credentials | Notes |
| --- | --- | --- |
| Libretro | None | Recommended for initial testing; CRC/DAT lookup; some artwork or metadata may be missing |
| LaunchBox | None | Downloads a large metadata ZIP and builds a local index the first time it is used |
| ScreenScraper | Developer and user credentials | Experimental; requires authorization and testing against the service |

Set `fallback = false` to avoid invoking secondary providers. With LaunchBox fallback enabled and metadata requested, a Libretro artwork hit may still cause a LaunchBox lookup for missing metadata.

**Do not publish your `settings.json`, logs, cached databases, or any API credentials.** The repository's ignore rules exclude these local artifacts.

## Known limitations

- The legacy Xbox Python runtime and live ScreenScraper API integration have not been fully validated for v0.6.
- The LaunchBox initial indexing pass is very slow on original Xbox hardware; its progress percentage may remain at zero even while record counts increase.
- Not all regional ROM titles correspond to artwork repository names; some media requests return HTTP 404.
- A downloaded image is validated structurally, not fully decoded. Original PNG data may be stored in files with a `.jpg` name to match XBMC-Emustation conventions.
- Large-scale scraping stability and all supported systems need further testing.
- Database update checks are **not automatic**: a cached database is reused until manually replaced or removed.

See [ROADMAP.md](ROADMAP.md), [CHANGELOG.md](CHANGELOG.md), and [developer notes](docs/ARCHITECTURE.md).

## ScreenScraper integration

We are seeking developer API access to provide a lower-overhead metadata and artwork provider for original Xbox hardware. The intended design is sequential, rate-limit-aware requests with on-device caching and no external scraping server. Developer credentials will **not** be embedded in the public source.

Project contributors are welcome to help test API compatibility, document media mappings, and improve efficient caching, authentication and quota handling.

## Source and licensing

This repository contains the project's original Python source files. Third-party databases, artwork, ROMs and credentials are not included. **A source license has not yet been selected; no license is granted by default until one is added.** Please open an issue before redistributing modified builds.

## Disclaimer

Use only ROMs and media that you are authorized to use. This independent project is not endorsed by the XBMC-Emustation or data-provider teams.
