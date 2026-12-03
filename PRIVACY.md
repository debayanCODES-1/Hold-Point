# Hold Point privacy

The Phase 1 seed stores fictional project records in a local SQLite database. Carrier and scanner identifiers are seeded synthetic UUIDs. The sample images contain generated equipment, documents, and inventory. The two audio clips are synthesized from scripted text and attributed to fictional site roles.

The Phase 1 API exposes health and OpenAPI routes. It accepts no camera or microphone uploads, and it has no analytics or tracking. The kit contains no GPS coordinates, personal identifiers, images of people, or recordings of real voices.

When capture is added, each installation will use a random device UUID. The browser must apply face and person blurring before uploading images, and the demo will continue to use synthetic audio.
