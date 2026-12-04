import argparse
from decimal import Decimal
import ssl
import socket
import sys
import ipaddress
import json

import protocol

def main():
    parser = argparse.ArgumentParser(
        prog="ATM",
    )
    parser.add_argument("-a", metavar="ACCOUNT NAME", required=True)
    parser.add_argument("-s", metavar="AUTH FILE", type=str, default="bank.auth")
    parser.add_argument("-i", metavar="IP ADDRESS", type=str, default="127.0.0.1")
    parser.add_argument("-p", metavar="PORT NUMBER", type=int, default=3000)
    parser.add_argument("-c", metavar="CARD FILE", type=str)

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("-n", metavar="BALANCE", help="Create Account", type=str)
    group.add_argument("-d", metavar="AMOUNT", help="Deposit", type=str)
    group.add_argument("-w", metavar="WITHDRAW", help="Withdraw", type=str)
    group.add_argument("-g", help="Gets the current balance", action='store_true')

    try:
        args = parser.parse_args()
    except SystemExit:
        exit(255)

    if args.c is None:
        args.c = f"{args.a}.card"

    try:
        if args.i is not None:
            addr = ipaddress.IPv4Address(args.i)
        else:
            addr = ipaddress.IPv4Address("127.0.0.1")
    except Exception:
        print("Bad IP Address", file=sys.stderr)
        exit(63)

    if args.p < 1024 or args.p > 65535:
        print("Bad Port", file=sys.stderr)
        exit(63)

    context = ssl.create_default_context(cafile="bank.auth")
    context.check_hostname = False

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM, 0) as sock:
            with context.wrap_socket(sock) as ssock:
                ssock.settimeout(10)
                ssock.connect((str(addr), args.p))

                if args.n is not None:
                    create_account(ssock, args.a, args.c, args.n)
                elif args.d is not None:
                    deposit(ssock, args.a, args.c, args.d)
                elif args.w is not None:
                    withdraw(ssock, args.a, args.c, args.w)
                elif args.g:
                    get_balance(ssock, args.a, args.c)
    except TimeoutError:
        print("[PROTOCOL ERROR] Timeout", file=sys.stderr)
        exit(63)
    except ConnectionError as e:
        print(e, file=sys.stderr)
        exit(63)
    except protocol.ProtocolError as e:
        print("[PROTOCOL ERROR]", e.message, file=sys.stderr)
        exit(63)
    except protocol.BankError as e:
        print("[BANK ERROR]", e.message, file=sys.stderr)
        exit(255)
    except FileNotFoundError:
        print("File not found", file=sys.stderr)
        exit(255)

def read_card_file(file: str) -> bytes:
    with open(file, "rb") as f:
        card = f.read()
        return card

def create_account(sock: socket.socket, account: str, card_file: str, balance: str) -> None:
    protocol.send({
        "type": "new account",
        "name": account,
        "balance": balance
    }, sock)

    msg = protocol.recv(sock)

    protocol.assert_packet_type(msg, "new account success")
    try:
        card = bytes(protocol.assert_packet_key(msg, "card", list))
    except Exception:
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.MALFORMED_PACKET)

    with open(card_file, "wb") as file:
        file.write(card)

    print(json.dumps({
        "account": account,
        "initial_balance": float(Decimal(balance))
    }), flush=True)

def deposit(sock: socket.socket, account: str, card_file: str, amount: str) -> None:
    money = protocol.read_money(amount)
    protocol.send({
        "type": "deposit",
        "name": account,
        "card": list(read_card_file(card_file)),
        "amount": amount
    }, sock)

    msg = protocol.recv(sock)
    protocol.assert_packet_type(msg, "deposit success")

    print(json.dumps({
        "account": account,
        "deposit": float(money)
    }), flush=True)

def withdraw(sock: socket.socket, account: str, card_file: str, amount: str) -> None:
    money = protocol.read_money(amount)
    protocol.send({
        "type": "withdraw",
        "name": account,
        "card": list(read_card_file(card_file)),
        "amount": amount
    }, sock)

    msg = protocol.recv(sock)
    protocol.assert_packet_type(msg, "withdraw success")

    print(json.dumps({
        "account": account,
        "withdraw": float(money)
    }), flush=True)

def get_balance(sock: socket.socket, account: str, card_file: str) -> None:
    protocol.send({
        "type": "get balance",
        "name": account,
        "card": list(read_card_file(card_file)),
    }, sock)

    msg = protocol.recv(sock)
    protocol.assert_packet_type(msg, "get balance success")
    try:
        money = Decimal(protocol.assert_packet_key(msg, "balance", str))
    except Exception:
        raise protocol.BankError(protocol.BankErrorCodes.BAD_CURRENCY)

    print(json.dumps({
        "account": account,
        "balance": float(money)
    }), flush=True)

if __name__ == "__main__":
    main()
