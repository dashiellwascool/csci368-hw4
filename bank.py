import argparse
from decimal import Decimal
import json
import sys
from typing import Dict
import pathlib

import auth
import ssl
import socket

import protocol

class Account:
    name: str
    card: bytes
    balance: Decimal

    def __init__(self, name: str, balance: Decimal) -> None:
        self.name = name
        self.card = auth.generate_password()
        self.balance = balance

accounts: Dict[str, Account] = {}

def verify_account(msg: dict) -> Account:
    name = protocol.assert_packet_key(msg, "name", str)
    try:
        card = bytes(protocol.assert_packet_key(msg, "card", list))
    except Exception:
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.MALFORMED_PACKET)

    if name not in accounts:
        raise protocol.BankError(protocol.BankErrorCodes.BAD_AUTHENTICATION)

    acc = accounts[name]

    if acc.card != card:
        raise protocol.BankError(protocol.BankErrorCodes.BAD_AUTHENTICATION)

    return acc

def main():
    # parse arguments
    parser = argparse.ArgumentParser(
        prog="Bank",
    )

    parser.add_argument("-p", type=int, help="port", default=3000)
    parser.add_argument("-s", type=str, help="auth file", default="bank.auth")

    try:
        args = parser.parse_args()
    except SystemExit:
        exit(255)

    port = args.p
    if port < 1024 or port > 65535:
        print("bad port", file=sys.stderr)
        exit(255)


    auth_file = args.s
    if pathlib.Path(auth_file).is_file():
        print("auth file already exists", file=sys.stderr)
        exit(255)

    password = auth.make_auth_files(auth_file, "certs.pem")
    try:
        host(port, password)
    except KeyboardInterrupt:
        pass

def host(port: int, password: bytes):
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain("certs.pem", password=password)
    context.check_hostname = False

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM, 0) as sock:
        try:
            sock.bind(('0.0.0.0', port))
            sock.listen(5)
            with context.wrap_socket(sock, server_side=True) as ssock:
                while True:
                    conn, _ = ssock.accept()
                    conn.settimeout(10)
                    try:
                        handle_client(conn)
                    except protocol.BankError as e:
                        try:
                            protocol.send(e.to_packet(), conn)
                        except Exception:
                            pass
                        conn.close()
                    except protocol.ProtocolError as e:
                        print("protocol_error", flush=True)
                        # attempt to tell the client about the problem, but if it fails its whatever
                        try:
                            protocol.send(e.to_packet(), conn)
                        except Exception:
                            pass
                        conn.close()
                    except ConnectionError:
                        print("protocol error", flush=True)
                    except TimeoutError:
                        print("protocol error", flush=True)
        except ConnectionError as e:
            print(e, file=sys.stderr)
            exit(255)

def handle_client(conn: socket.socket):
    try:
        msg = protocol.recv(conn)
    except protocol.BankError:
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.UNEXPECTED_PACKET)
    if msg["type"] == "new account":
        new_account(conn, msg)
    elif msg["type"] == "deposit":
        deposit(conn, msg)
    elif msg["type"] == "withdraw":
        withdraw(conn, msg)
    elif msg["type"] == "get balance":
        get_balance(conn, msg)
    else:
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.UNKNOWN_PACKET)

def new_account(conn: socket.socket, msg: dict) -> None:
    name = protocol.assert_packet_key(msg, "name", str)
    balance = protocol.assert_packet_key(msg, "balance", str)

    if not protocol.is_valid_str(name) or len(name) == 0 or len(name) > 127 or name == "." or name == "..":
        raise protocol.BankError(protocol.BankErrorCodes.BAD_ACCOUNT_NAME)

    money = protocol.read_money(balance)

    if money < 10:
        raise protocol.BankError(protocol.BankErrorCodes.BAD_CURRENCY)

    if name in accounts:
        raise protocol.BankError(protocol.BankErrorCodes.NAME_TAKEN)

    acc = Account(name, money)
    accounts[name] = acc

    print(json.dumps({
        "account": name,
        "initial_balance": float(money)
    }), flush=True)

    protocol.send({
        "type": "new account success",
        "card": list(acc.card),
    }, conn)

def deposit(conn: socket.socket, msg: dict) -> None:
    acc = verify_account(msg)
    amount = protocol.read_money(protocol.assert_packet_key(msg, "amount", str))

    new_balance = acc.balance + amount
    protocol.assert_valid_money(new_balance, error=protocol.BankErrorCodes.DEPOSIT_FAILED)

    protocol.send({
        "type": "deposit success",
    }, conn)

    print(json.dumps({
        "account": acc.name,
        "deposit": float(amount)
    }), flush=True)

    acc.balance = new_balance

def withdraw(conn: socket.socket, msg: dict) -> None:
    amount = protocol.read_money(protocol.assert_packet_key(msg, "amount", str))
    acc = verify_account(msg)

    new_balance = acc.balance - amount
    if new_balance < 0:
        raise protocol.BankError(protocol.BankErrorCodes.INSUFFICIENT_BALANCE)
    protocol.assert_valid_money(new_balance)

    protocol.send({
        "type": "withdraw success",
    }, conn)

    print(json.dumps({
        "account": acc.name,
        "withdraw": float(amount)
    }), flush=True)

    acc.balance = new_balance

def get_balance(conn: socket.socket, msg: dict) -> None:
    acc = verify_account(msg)

    protocol.send({
        "type": "get balance success",
        "name": acc.name,
        "balance": str(acc.balance)
    }, conn)

    print(json.dumps({
        "account": acc.name,
        "balance": float(acc.balance)
    }), flush=True)

if __name__ == "__main__":
    main()
