# Contributing

Thank you for helping. All kinds of help are welcome, in Bangla or English.

## Ways to help

- **Report a problem**: open an issue with what you saw, where on the map, and your browser.
- **Translations**: UI text lives in `js/i18n.js`. Each key needs both `en` and `bn`.
- **Data checks**: if a district or upazila name or boundary looks wrong, open an issue with the correct name and a source.
- **Recorded disasters**: events from FFWC, DDM, UNOSAT or news reports help validate the map. Open an issue with the date, place and a link.
- **Code**: the map is plain HTML, CSS and JavaScript with Leaflet. No build step.

## Pull requests

1. Fork the repository and create a branch.
2. Keep each pull request to one change, and describe what it changes and why.
3. Test the map locally with `python -m http.server`.
4. Do not commit large data files by hand. Change the scripts in `scripts/` instead; the Update data workflow rebuilds `data/`.
