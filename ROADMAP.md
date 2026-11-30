# Roadmap

Development priorities are informed by testing on real original Xbox hardware.

## Near term
- [ ] Obtain ScreenScraper developer API credentials; validate authentication and game/media endpoints.
- [ ] Add per-game response caching and quotas/backoff for ScreenScraper.
- [ ] Allow configurable provider priority; investigate ScreenScraper as primary or fallback to Libretro.
- [ ] Make fallback selection per missing asset category reliable and observable.
- [ ] Improve image availability by matching alternate regional titles and actual repository filenames.
- [ ] Improve result reporting and retry behavior.

## Performance and reliability
- [ ] Reduce or avoid heavyweight Xbox-side LaunchBox indexing.
- [ ] Fix LaunchBox index percentage and provide meaningful time estimates.
- [ ] Optional PC-based LaunchBox index generation.
- [ ] Update cached provider databases safely and on demand.
- [ ] Reuse parsed Libretro DAT data and cache ROM hashes where useful.
- [ ] Expand hardware tests, especially long sessions and low-memory scenarios.

## Integration
- [ ] Deeper XBMC-Emustation skin/menu integration.
- [ ] More comprehensive README, screenshots and installation validation.
- [ ] Determine and document the appropriate open-source license after dependency review.

Suggestions, reproducible bug reports and hardware test logs are welcome in GitHub Issues. Never attach credentials or user settings files.
