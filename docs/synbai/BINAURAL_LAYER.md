# Optional binaural layer

Synbai Music can add a quiet stereo tone layer after generation. The option is
off by default and is enabled from the standalone app's checkbox.

- Available carrier centers: 432 Hz, 528 Hz, and 963 Hz. The checkbox group
  selects which carriers to include; 528 Hz is selected by default.
- Left/right tone separation: 6 Hz, offset by 3 Hz around each carrier center.
- Mix level: -42 dBFS, split across the three carrier pairs.
- Stereo headphones are recommended so the separate channel tones remain
  distinct. Speakers can blend the channels together.

The layer is mixed after the ACE-Step or GGUF generation result is returned, so
the generation backend does not need to support the effect. This setting does
not promise a medical or relaxation outcome; it controls only the audio signal
mixed into the exported track.

The local API accepts `binaural_enabled: true` and a list such as
`binaural_frequencies: [528]` on `/release_task`.
