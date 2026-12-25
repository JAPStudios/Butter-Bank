#!/usr/bin/env python3
"""Sign and submit a Milkchain transaction."""
import argparse,json,urllib.request,urllib.error
from urllib.parse import urlparse
from pathlib import Path
from wallet import read_wallet

MAX_NODE_RESPONSE_BYTES = 4 * 1024 * 1024


def validate_node_url(value):
    """Require HTTPS for remote nodes; permit plain HTTP only on loopback."""
    if not isinstance(value, str):
        raise ValueError("node URL must be a string")
    parsed = urlparse(value)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username or parsed.password or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment):
        raise ValueError("node must be a base HTTP(S) URL without credentials, path, query, or fragment")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("node URL has an invalid port") from exc
    if parsed.scheme != "https" and parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("remote wallet nodes must use HTTPS")
    return value.rstrip("/")



def read_limited_response(response, max_bytes=MAX_NODE_RESPONSE_BYTES):
    if not isinstance(max_bytes, int) or isinstance(max_bytes, bool) or max_bytes < 1:
        raise ValueError('response size limit must be a positive integer')
    headers = response.headers
    lengths = headers.get_all('Content-Length', [])
    if len(lengths) > 1:
        raise ValueError('duplicate response Content-Length')
    if lengths:
        raw_length = lengths[0]
        if not raw_length.isascii() or not raw_length.isdecimal():
            raise ValueError('invalid response Content-Length')
        if int(raw_length) > max_bytes:
            raise ValueError('node response exceeds size limit')
    raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError('node response exceeds size limit')
    if lengths and len(raw) != int(lengths[0]):
        raise ValueError('incomplete node response')
    return raw

def canon(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def next_account_nonce(account, mempool, public_key):
    """Select the next nonce from one confirmed account and its pending sends."""
    if (not isinstance(account, dict) or account.get("address") != public_key
            or not isinstance(account.get("nonce"), int)
            or isinstance(account.get("nonce"), bool) or account["nonce"] < 0):
        raise ValueError("node returned an invalid account response")
    if not isinstance(mempool, dict) or not isinstance(mempool.get("transactions"), list):
        raise ValueError("node returned an invalid mempool response")
    next_nonce = account["nonce"] + 1
    pending = set()
    for item in mempool["transactions"]:
        if not isinstance(item, dict) or item.get("sender") != public_key:
            continue
        nonce = item.get("nonce")
        if not isinstance(nonce, int) or isinstance(nonce, bool) or nonce < 1:
            raise ValueError("node returned an invalid pending transaction nonce")
        if nonce >= next_nonce:
            pending.add(nonce)
    # Reuse the first gap. A higher pending nonce does not prove every
    # lower nonce was accepted or is still present in the node's mempool.
    while next_nonce in pending:
        next_nonce += 1
    return next_nonce


def get_json(url):
    req=urllib.request.Request(url,headers={'Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=5) as r: return json.loads(read_limited_response(r))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--wallet',required=True)
    p.add_argument('--node',default='http://127.0.0.1:8333')
    p.add_argument('--chain-id')
    p.add_argument('--to',required=True)
    p.add_argument('--amount',type=int,required=True)
    p.add_argument('--fee',type=int,default=0)
    p.add_argument('--nonce',type=int)
    a=p.parse_args()
    if a.amount<=0: p.error('--amount must be greater than zero')
    if a.fee<0: p.error('--fee cannot be negative')
    try: recipient=bytes.fromhex(a.to)
    except ValueError: p.error('--to must be a 32-byte hexadecimal public key')
    if len(recipient)!=32: p.error('--to must be a 32-byte hexadecimal public key')
    try:
        key, public_hex = read_wallet(a.wallet)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        p.error(f'invalid wallet file: {exc}')
    try: node=validate_node_url(a.node)
    except ValueError as e: p.error(str(e))
    try:
        status=get_json(node+'/status')
        account=get_json(node+'/balance?address='+public_hex)
        mempool=get_json(node+'/mempool?address='+public_hex)
    except Exception as e:
        p.error(f'cannot read node status and balances: {e}')
    chain_id=status.get('chain_id')
    if not isinstance(chain_id,str) or not chain_id: p.error('node returned an invalid chain ID')
    if a.chain_id and a.chain_id!=chain_id: p.error('provided chain ID does not match the node')
    nonce=a.nonce
    if nonce is None:
        try:
            nonce=next_account_nonce(account,mempool,public_hex)
        except ValueError as e: p.error(str(e))
    if not isinstance(nonce,int) or isinstance(nonce,bool) or nonce<1: p.error('--nonce must be a positive integer')
    tx={'chain_id':chain_id,'sender':public_hex,'recipient':a.to.lower(),'amount':a.amount,'fee':a.fee,'nonce':nonce}
    tx['signature']=key.sign(canon(tx)).hex()
    req=urllib.request.Request(node+'/tx',data=canon(tx),headers={'Content-Type':'application/json','Accept':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=5) as r: print(read_limited_response(r).decode())
    except urllib.error.HTTPError as e:
        print(read_limited_response(e).decode())
        raise SystemExit(1)
    except OSError as e:
        p.error(f'cannot submit transaction: {e}')
if __name__=='__main__': main()
