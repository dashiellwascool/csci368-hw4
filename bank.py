import argparse
from decimal import Decimal
import decimal
import json
from typing import Dict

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
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.BAD_AUTHENTICATION)

    acc = accounts[name]

    if acc.card != card:
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.BAD_AUTHENTICATION)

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
            while True:
                conn, _ = ssock.accept()
                conn.settimeout(10)
                try:
                    handle_client(conn)
                except protocol.ProtocolError as e:
                    print("protocol_error")
                    # attempt to tell the client about the problem, but if it fails its whatever
                    try:
                        protocol.send(e.to_packet(), conn)
                    except Exception as ex:
                        print(ex)
                        pass
                    conn.close()
                except ConnectionError:
                    print("protocol error")

def handle_client(conn: socket.socket):
    msg = protocol.recv(conn)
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
    name = msg.get("name", None)
    balance = msg.get("balance", None)

    if name is None or not isinstance(name, str) or not protocol.is_valid_str(name):
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.BAD_ACCOUNT_NAME)

    assert balance is not None and isinstance(name, str)

    if len(name) == 0 or len(name) > 127 or name == "." or name == "..":
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.BAD_ACCOUNT_NAME)

    if balance is None or not isinstance(balance, str):
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.BAD_CURRENCY)
    money = protocol.read_money(balance)

    if money < 10:
        raise protocol.ProtocolError(protocol.ProtocolErrorCodes.BAD_CURRENCY)

    if name in accounts:
        raise protocol.BankError(protocol.BankErrorCodes.NAME_TAKEN)

    acc = Account(name, money)
    accounts[name] = acc

    print(json.dumps({
        "account": name,
        "initial_balance": float(money)
    }))

    protocol.send({
        "type": "new account success",
        "name": name,
        "card": list(acc.card),
        "balance": float(acc.balance)
    }, conn)

def deposit(conn: socket.socket, msg: dict) -> None:
    acc = verify_account(msg)
    amount = protocol.read_money(protocol.assert_packet_key(msg, "amount", str))

    new_balance = acc.balance + amount
    protocol.assert_valid_money(new_balance)

    acc.balance = new_balance

    protocol.send({
        "type": "deposit success",
        "name": acc.name,
        "balance": float(new_balance)
    }, conn)

    print(json.dumps({
        "account": acc.name,
        "deposit": float(amount)
    }))

def withdraw(conn: socket.socket, msg: dict) -> None:
    amount = protocol.read_money(protocol.assert_packet_key(msg, "amount", str))
    acc = verify_account(msg)

    new_balance = acc.balance - amount
    protocol.assert_valid_money(new_balance)

    acc.balance = new_balance

    protocol.send({
        "type": "withdraw success",
        "name": acc.name,
        "balance": float(new_balance)
    }, conn)

    print(json.dumps({
        "account": acc.name,
        "withdraw": float(amount)
    }))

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
    }))

if __name__ == "__main__":
    main()
