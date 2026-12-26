# Will the caller receive a complete report or each event as it arrives?

From the repository root, use Python 3.11+ on macOS or Linux.

```bash
python3 -B http-response-boundaries/check.py report
python3 -B http-response-boundaries/check.py stream
```

Both commands run a client, a small reverse proxy and an origin on loopback
with synthetic data. No Floo account, hosted app or model required.

## One report response

The first test verifies the exact CSV bytes. A proxy with a shorter read
deadline returns 504 while the origin is silent. Another proxy sends 200
but closes after five bytes. The client detects the missing bytes using
the declared content length.

For a four-minute wait before headers, run
`python3 -B http-response-boundaries/check.py report --full`.
This changes only the successful case from a 0.3-second wait to 240 seconds.
The other cases stay short. The socket timeouts limit individual waits.
A separate elapsed-time assertion checks the complete response against
300 seconds. Sleep substitutes for computation.

See [report timeouts](https://getfloo.com/docs/guides/scaling#does-the-caller-wait-for-the-whole-report).

## One event per second

Compare three HTTP 200 responses. The streaming proxy passes through
`one`, `two`, `done` near 0, 1 and 2 seconds. The buffering proxy delivers
all three around two seconds. The unfinished response ends after the
`done` line without a blank line, so only two events count.

The half-second gap checks apply to this fixed cadence on an unloaded
machine. The parser handles the fixture's single-line LF events only.
These timings exercise a Python proxy. Measure the public URL with the
actual client before drawing conclusions about a hosted route.

Two more checks interrupt the stream after `one`. In the first, the origin
goes quiet. The proxy hits its 250 ms read timeout and ends the response
without `done`. The client already has HTTP 200. In the second, the client
closes the response. The proxy detects EOF on this bodyless HTTP/1.0
exchange and closes its upstream connection. Both tests require the
origin to observe the disconnect. An application that starts separate
work must also cancel that work and verify it stopped.

See [stream delivery](https://getfloo.com/docs/guides/networking#can-i-stream-a-model-response-one-event-at-a-time).
