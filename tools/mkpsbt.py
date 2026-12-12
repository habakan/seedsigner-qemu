"""Write an unsigned PSBT for "abandon" x11 "about" (m/84'/0'/0'), as base64.

usage: uv run --with embit==0.8.0 tools/mkpsbt.py OUT.psbt
"""
import sys
from binascii import b2a_base64

from embit import bip32, bip39, script
from embit.psbt import PSBT, DerivationPath
from embit.transaction import Transaction, TransactionInput, TransactionOutput

H = 0x80000000
root = bip32.HDKey.from_seed(bip39.mnemonic_to_seed("abandon " * 11 + "about"))
account = [84 + H, H, H]


def key(change, index):
    path = account + [change, index]
    return root.derive(path).get_public_key(), DerivationPath(root.my_fingerprint, path)


def make():
    pub, der = key(0, 0)
    change_pub, change_der = key(1, 0)
    other = bip32.HDKey.from_seed(b"\x01" * 32).get_public_key()
    prev = Transaction(vin=[TransactionInput(b"\x11" * 32, 0)],
                       vout=[TransactionOutput(100_000, script.p2wpkh(pub))])
    tx = Transaction(vin=[TransactionInput(prev.txid(), 0)],
                     vout=[TransactionOutput(60_000, script.p2wpkh(other)),
                           TransactionOutput(39_000, script.p2wpkh(change_pub))])
    psbt = PSBT(tx)
    psbt.inputs[0].non_witness_utxo = prev
    psbt.inputs[0].witness_utxo = prev.vout[0]
    psbt.inputs[0].bip32_derivations[pub] = der
    psbt.outputs[1].bip32_derivations[change_pub] = change_der
    return psbt


if __name__ == "__main__":
    with open(sys.argv[1], "w") as f:
        f.write(b2a_base64(make().serialize(), newline=False).decode())
