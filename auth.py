import datetime

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

password = None

def make_auth_files(file):
    ca_key, ca_cert = make_ca_cert()
    server_key, server_cert = make_server_cert(ca_key, ca_cert)
    print(ca_cert)

    # write the ca cert to the auth file
    with open(file, "wb") as f:
        f.write(ca_cert.public_bytes(serialization.Encoding.PEM))

    # we also need a file for openssl with the server keys
    with open("certs.pem", "wb") as f:
        f.write(server_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        f.write(server_cert.public_bytes(serialization.Encoding.PEM))

def make_ca_cert():
    key = rsa.generate_private_key(65537, 4096)

    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "authority")])

    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .not_valid_before(datetime.datetime.today() - datetime.timedelta(days=1))
        .not_valid_after(datetime.datetime.today() + datetime.timedelta(days=365)) # Please do not leave the program running for a whole year thanks
        .serial_number(x509.random_serial_number())
        .public_key(key.public_key())
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(key, hashes.SHA256())
    )

    return key, cert

def make_server_cert(ca_key, ca_cert):
    key = rsa.generate_private_key(65537, 4096)

    subject = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "bank")
    ])

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(ca_cert.subject)
        .not_valid_before(datetime.datetime.today() - datetime.timedelta(days=1))
        .not_valid_after(datetime.datetime.today() + datetime.timedelta(days=365))
        .serial_number(x509.random_serial_number())
        .public_key(key.public_key())
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256())
    )

    return key, cert
