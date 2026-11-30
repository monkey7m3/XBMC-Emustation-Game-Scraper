# Architecture notes

## Runtime and data flow

`default.py` provides the XBMC user interface, settings, ScreenScraper HTTP client, media writing and batch processing.

`providers.py` contains Libretro DAT lookup, thumbnail URL selection, and LaunchBox provider integration.

`lbindex.py` builds and reads a persistent LaunchBox index from a downloaded ZIP archive. The index consists of hashed JSON Lines buckets, separate from the original source ZIP. Index validity checks compare ZIP-member CRC, uncompressed size, index version and platform list.

`artwork.py` provides optional legacy PNG-to-JPEG conversion. It is disabled by default; avoiding conversion preserves image quality and CPU time.

## Storage

The application normally lives under `Q:\scripts\Game Scraper\`. It stores local configuration in `settings.json` and provider databases/indexes under `cache\`. Logs and interrupted-run checkpoints are local runtime artifacts, not source files.

## ROM identification

Libretro source DATs are parsed to search for CRC32, serial and normalized filename matches. For ScreenScraper, the client can send ROM hashes to the game-information API and request individual media. The provider must respect API policies and quota limits.

## Constraints

Original Xbox hardware has approximately 64 MB system RAM and a 733 MHz CPU; Python-side large XML processing and image conversion are expensive. The current LaunchBox source is approximately 111 MB compressed and over 500 MB uncompressed. LaunchBox indexing is an experimental feature rather than a recommended default.

## API and security

Never include developer credentials, API passwords, user accounts, cached provider content or ROM files in commits. `settings.json` may contain sensitive credentials and must remain untracked. API response and media availability vary by provider; the absence of an image does not necessarily mean the ROM match failed.

The current ScreenScraper path is preliminary. Its code is shared for review; successful live authorization, quota handling and broad hardware compatibility are not yet established.
