import argparse
import auth
import ssl
import socket

def main():
    # parse arguments
    parser = argparse.ArgumentParser(
        prog="Bank",
        description="Bank",
        epilog="Bank"
    )

    parser.add_argument("-p", type=int, metavar="PORT", default=3000)
    parser.add_argument("-s", type=str, metavar="AUTH FILE", default="bank.auth")

    try:
        args = parser.parse_args()
    except SystemExit:
        exit(255)

    port = args.p
    auth_file = args.s

    password = auth.make_auth_files(auth_file, "certs.pem")
    host(port, password)

def host(port: int, password: bytes):
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain("certs.pem", password=password)
    context.check_hostname = False

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM, 0) as sock:
        sock.bind(('0.0.0.0', port))
        sock.listen(5)
        with context.wrap_socket(sock, server_side=True) as ssock:
            conn, addr = ssock.accept()

if __name__ == "__main__":
    main()
