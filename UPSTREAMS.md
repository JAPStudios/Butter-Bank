# Upstream source mirrors

The directories below are Git submodules pinned to exact upstream commits. They are source references for review and possible future use; adding a submodule does not wire its SDK into Butter Bank's runtime.

| Local path | Upstream repository | Pinned commit | License / status |
| --- | --- | --- | --- |
| `upstream/open-payments-python-sdk` | [interledger/open-payments-python-sdk](https://github.com/interledger/open-payments-python-sdk) | Existing pinned submodule | Verify upstream license before redistribution |
| `upstream/stripe-python` | [stripe/stripe-python](https://github.com/stripe/stripe-python) | Existing pinned submodule | MIT |
| `upstream/paypal-python-server-sdk` | [paypal/PayPal-Python-Server-SDK](https://github.com/paypal/PayPal-Python-Server-SDK) | Existing pinned submodule | PayPal SDK License |
| `upstream/xrpl-py` | [XRPLF/xrpl-py](https://github.com/XRPLF/xrpl-py) | Existing pinned submodule | Verify upstream license before redistribution |
| `upstream/algorand-python-sdk` | [algorand/py-algorand-sdk](https://github.com/algorand/py-algorand-sdk) | Existing pinned submodule | MIT |
| `upstream/open-payments-go` | [interledger/open-payments-go](https://github.com/interledger/open-payments-go) | Existing pinned submodule | Apache-2.0 |
| `upstream/open-payments-dotnet` | [interledger/open-payments-dotnet](https://github.com/interledger/open-payments-dotnet) | Existing pinned submodule | Apache-2.0 |
| `upstream/paypal-typescript-server-sdk` | [paypal/PayPal-TypeScript-Server-SDK](https://github.com/paypal/PayPal-TypeScript-Server-SDK) | `b02a9b9c8f53418d6278928fa41b174803037277` | PayPal SDK License; currently documents five API endpoint groups |
| `upstream/xrpl-js` | [XRPLF/xrpl.js](https://github.com/XRPLF/xrpl.js) | `8c2ed7df3b3f2f0cef6c4950d93f35ba78932c0f` | ISC |

The PayPal TypeScript SDK exposes Orders, Payments, Vault, Transaction Search and Subscriptions API controllers. The XRPL JavaScript SDK supports XRP Ledger account operations, transaction submission, payment paths, subscriptions and ledger queries. Neither is connected to customer banking flows by this source-mirror commit.
