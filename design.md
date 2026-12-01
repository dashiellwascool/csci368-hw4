# Design

The client and server communicate via JSON messages back and forth.
Each message is encrypted via TLS. The process is as follows:

## JSON Messaging

- The client and server communicate via simple JSON messages
- Each message has a `type` field followed by the data for that
message.
- Most of the time the client and server know what `type` to
expect, and use that field merely to verify things are in order.
- the length of a message is sent first as a 4 byte integer, followed
by the message itself.
- Messages are capped at 1024 bytes long.
- Every message is verified by the receiver, and the connection is immediately
dropped if something unexpected happens. As a courtesy, the server will attempt
to send an error message, which have types `protocol error` and `bank error`.

## Security & Encryption

- The connection is encrypted and verified via TLS.
- On startup, the server creates a certificate authority and places
it in the auth file. This certificate is then used to sign the server's certificate.
- The client is configured to only trust servers with a certificate
signed by the certificate authority, which is only the bank server.
- The client is also configured to ignore the hostname check as it
is not possible. Man in the middle attacks should be prevented by an
attackers inability to create a new trusted certificate.
