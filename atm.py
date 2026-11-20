import argparse
import ssl
import socket

def main():
    # Parse arguments
    parser = argparse.ArgumentParser()
    parser.add_argument("-a", help="account name (required)")
    parser.add_argument("-p", help="port number", type=int)
    args = parser.parse_args()

    context = ssl.create_default_context(cafile="bank.auth")
    context.check_hostname = False

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM, 0) as sock:
        with context.wrap_socket(sock) as ssock:
            ssock.connect(("127.0.0.1", 8081))


if __name__ == "__main__":
    main()
