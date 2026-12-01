from decimal import Decimal, InvalidOperation
from enum import Enum
import json
import socket
import re

MAX_LENGTH = 1024

class ProtocolErrorCodes(Enum):
    TOO_LONG = 1
    DECODE_ERROR = 2
    UNKNOWN_PACKET = 3
    UNEXPECTED_PACKET = 4
    MALFORMED_PACKET = 5

class ProtocolError(Exception):
    def __init__(self, code: ProtocolErrorCodes):
        super().__init__()
        self.code = code
        if self.code == ProtocolErrorCodes.TOO_LONG:
            self.message = "Recieved packet that is too long"
        elif self.code == ProtocolErrorCodes.DECODE_ERROR:
            self.message = "Failed to decode packet"
        elif self.code == ProtocolErrorCodes.UNKNOWN_PACKET:
            self.message = "Recieved unkown packet type"
        elif self.code == ProtocolErrorCodes.UNKNOWN_PACKET:
            self.message = "Unknown packet"
        elif self.code == ProtocolErrorCodes.UNEXPECTED_PACKET:
            self.message = "Unexpected packet"
        elif self.code == ProtocolErrorCodes.MALFORMED_PACKET:
            self.message = "Recieved malformed packet"

    def to_packet(self) -> object:
        return {
            "type": "protocol error",
            "code": self.code.value,
            "message": self.message
        }

class BankErrorCodes(Enum):
    NAME_TAKEN = 1
    DEPOSIT_FAILED = 2
    INSUFFICIENT_BALANCE = 3
    BAD_CURRENCY = 4
    BAD_ACCOUNT_NAME = 5
    BAD_AUTHENTICATION = 6

class BankError(Exception):
    def __init__(self, code: BankErrorCodes):
        super().__init__()
        self.code = code
        if self.code == BankErrorCodes.NAME_TAKEN:
            self.message = "That name is taken"
        elif self.code == BankErrorCodes.DEPOSIT_FAILED:
            self.message = "Deposit failed"
        elif self.code == BankErrorCodes.INSUFFICIENT_BALANCE:
            self.message = "Insuficient balance"
        elif self.code == BankErrorCodes.BAD_ACCOUNT_NAME:
            self.message = "Invalid account name"
        elif self.code == BankErrorCodes.BAD_CURRENCY:
            self.message = "invalid currency amount"
        elif self.code == BankErrorCodes.BAD_AUTHENTICATION:
            self.message = "Incorrect username or card file"
    def to_packet(self) -> object:
        return {
            "type": "bank error",
            "code": self.code.value,
            "message": self.message
        }

def read_money(s: str, check_max=True) -> Decimal:
    assert_valid_money_str(s)
    try:
        money = Decimal(s)
    except InvalidOperation:
        raise BankError(BankErrorCodes.BAD_CURRENCY)
    rounded_money = round(money, 2)

    if money != rounded_money:
        raise BankError(BankErrorCodes.BAD_CURRENCY)

    if check_max and money > Decimal("4294967295.99"):
        raise BankError(BankErrorCodes.BAD_CURRENCY)

    assert_valid_money(rounded_money)

    return rounded_money

def assert_valid_money(money: Decimal, error=BankErrorCodes.BAD_CURRENCY):
    if (not money.is_normal() and money != 0) or money < 0:
        raise BankError(error)

def send(obj, sock):
    msg = json.dumps(obj).encode()
    sock.send(len(msg).to_bytes(4))
    sock.send(msg)

def recv(sock: socket.socket) -> dict:
    len_bytes = bytes()
    while len(len_bytes) < 4:
        len_bytes += sock.recv(4 - len(len_bytes))

    length = int.from_bytes(len_bytes)
    if length > MAX_LENGTH:
        raise ProtocolError(ProtocolErrorCodes.TOO_LONG)
    buf = bytes()

    while len(buf) < length:
        buf += sock.recv(length - len(buf))
    try:
        msg = json.loads(buf.decode())
    except json.decoder.JSONDecodeError:
        raise ProtocolError(ProtocolErrorCodes.DECODE_ERROR)

    if "type" not in msg or not isinstance(msg["type"], str):
        raise ProtocolError(ProtocolErrorCodes.UNKNOWN_PACKET)
    if msg["type"] == "error":
        if "code" not in msg or not isinstance(msg["code"], int):
            raise ProtocolError(ProtocolErrorCodes.MALFORMED_PACKET)
        raise ProtocolError(ProtocolErrorCodes(msg["code"]))
    if msg["type"] == "bank error":
        if "code" not in msg or not isinstance(msg["code"], int):
            raise ProtocolError(ProtocolErrorCodes.MALFORMED_PACKET)
        raise BankError(BankErrorCodes(msg["code"]))

    return msg

def assert_packet_key(packet, key: str, _type):
    if key not in packet or not isinstance(packet[key], _type):
        raise ProtocolError(ProtocolErrorCodes.MALFORMED_PACKET)

    return packet[key]

def assert_packet_type(packet, _type: str):
    if packet["type"] != _type:
        raise ProtocolError(ProtocolErrorCodes.MALFORMED_PACKET)

def is_valid_str(s: str) -> bool:
    return re.match(r"^[_\-\.0-9a-z]*$", s) is not None

def assert_valid_money_str(s: str):
    if re.match(r"^(0|[1-9][0-9]*)\.[0-9][0-9]$", s) is not None:
        raise BankError(BankErrorCodes.BAD_CURRENCY)
