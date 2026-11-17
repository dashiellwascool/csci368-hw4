import argparse
import auth
cert = None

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

    auth.make_auth_files(auth_file)

if __name__ == "__main__":
    main()
