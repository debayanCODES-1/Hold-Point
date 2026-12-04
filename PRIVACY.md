# Hold Point privacy

## Browser capture

The browser requests camera access when the worker chooses **Enable camera**. QR scans are decoded locally. Only the spot payload is submitted. Project selection works without camera access.

For a personal photo the browser displays a blurred preview, reduces the capture to a six-pixel-wide raster on the device, and stops the camera. The check sends the fixed identifier `camera/unverified`. The application never uploads or persists the image, raw video, or QR camera frames. Camera tracks stop when capture closes or the tab is hidden.

A random install UUID is kept in browser local storage and may accompany API requests. The application has no GPS, person identity, face database, analytics, or microphone capture. All demo voices come from synthetic, scripted audio.

## Project server

The project database contains fictional project and device records, check outcomes, evidence, observations from the kit, resolved item identifiers, rule traces, recorded fixture decisions, and action drafts. A text inventory search is resolved against project keys. The audit stores lookup results and project references. Only named fixture media are served. Notification and RFI actions create local drafts.

SQLite state persists in the configured database file or the deployment volume. The supplied server command disables HTTP access logging. Hosting providers and TLS proxies have their own logging and retention settings.
