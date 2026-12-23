# Upstream source mirrors

The directories below are Git submodules pinned to exact upstream commits. They are source references for review and possible future use; adding a submodule does not wire an SDK into Butter Bank's runtime.

| Local path | Upstream repository | Pinned commit | License / status |
| --- | --- | --- | --- |
| `upstream/open-payments-python-sdk` | [interledger/open-payments-python-sdk](https://github.com/interledger/open-payments-python-sdk) | `898ff1f1a4e4f60a9c840381db786d5e7186c995` | Apache-2.0 |
| `upstream/stripe-python` | [stripe/stripe-python](https://github.com/stripe/stripe-python) | `70e4822ffb47213121ae535e15d53d097b3f0e46` | MIT |
| `upstream/paypal-python-server-sdk` | [paypal/PayPal-Python-Server-SDK](https://github.com/paypal/PayPal-Python-Server-SDK) | `778277d9e4f23f80a2c150433af2f49754c76a66` | PayPal SDK License |
| `upstream/xrpl-py` | [XRPLF/xrpl-py](https://github.com/XRPLF/xrpl-py) | `1fb6b15234590e8926d214bc13fc5a135ad55b39` | ISC |
| `upstream/algorand-python-sdk` | [algorand/py-algorand-sdk](https://github.com/algorand/py-algorand-sdk) | `189855d43cba5d20e66248693d74332052ccb08e` | MIT |
| `upstream/algorand-js-sdk` | [algorand/js-algorand-sdk](https://github.com/algorand/js-algorand-sdk) | `4c1014b26c1404b5b5bf53548cb986a1ff9650b1` | MIT |
| `upstream/algorand-go-sdk` | [algorand/go-algorand-sdk](https://github.com/algorand/go-algorand-sdk) | `6d0628575ac6be96769212d05a220f968c379bf2` | MIT |
| `upstream/open-payments-go` | [interledger/open-payments-go](https://github.com/interledger/open-payments-go) | `bedf1cb20940b296ca4a953383fa26488b27b313` | Apache-2.0 |
| `upstream/open-payments-dotnet` | [interledger/open-payments-dotnet](https://github.com/interledger/open-payments-dotnet) | `fa70cb8d5af4ca9f4e44a11e1117bfdf5d473c3b` | Apache-2.0 |
| `upstream/open-payments-node` | [interledger/open-payments-node](https://github.com/interledger/open-payments-node) | `6f7eb87ebf0c31107ba43a1aa036c4551f9bdbb9` | Apache-2.0 |
| `upstream/coinbase-mesh-sdk-go` | [coinbase/mesh-sdk-go](https://github.com/coinbase/mesh-sdk-go) | `d960f7c106544b73839bd29959426e909c35a1f9` | Apache-2.0 |
| `upstream/coinbase-wallet-sdk` | [coinbase/coinbase-wallet-sdk](https://github.com/coinbase/coinbase-wallet-sdk) | `dffc2bd88052bf0234922fb2b1feb07861251351` | MIT |
| `upstream/iota-rust-sdk` | [iotaledger/iota-rust-sdk](https://github.com/iotaledger/iota-rust-sdk) | `208519395d5403ceec9ed66a294565e721075e6a` | Apache-2.0 |
| `upstream/deso-js` | [deso-protocol/deso-js](https://github.com/deso-protocol/deso-js) | `915509ba76b4c50f8ff37fd4ecc437b427fb6967` | MIT |
| `upstream/near-sdk-rs` | [near/near-sdk-rs](https://github.com/near/near-sdk-rs) | `55ca2fe054928ab3befcc9725966db05a6dac6a5` | Apache-2.0 OR MIT |
| `upstream/paypal-typescript-server-sdk` | [paypal/PayPal-TypeScript-Server-SDK](https://github.com/paypal/PayPal-TypeScript-Server-SDK) | `b02a9b9c8f53418d6278928fa41b174803037277` | PayPal SDK License; currently documents five API endpoint groups |
| `upstream/xrpl-js` | [XRPLF/xrpl.js](https://github.com/XRPLF/xrpl.js) | `8c2ed7df3b3f2f0cef6c4950d93f35ba78932c0f` | ISC |
| `upstream/stellar-js-sdk` | [stellar/js-stellar-sdk](https://github.com/stellar/js-stellar-sdk) | `6608b21b42d2f50839068af999e2c329facc2bff` | Apache-2.0 |
| `upstream/stellar-go-sdk` | [stellar/go-stellar-sdk](https://github.com/stellar/go-stellar-sdk) | `139e828b6cb0dc2f014691fd9ca72bfff4598ee0` | Apache-2.0 |

Rust library for authoring NEAR smart contracts. JavaScript/TypeScript client SDK for DeSo blockchain applications. Go SDK for creating and interacting with Mesh API implementations. Modular Rust SDK for IOTA blockchain clients, with WebAssembly support where available. Browser JavaScript SDK for connecting applications to Coinbase Wallet and the Ethereum blockchain. The Algorand JavaScript SDK provides a typed JavaScript/TypeScript client for browsers and Node.js. The Algorand Go SDK provides HTTP clients for algod and kmd plus transaction signing and protocol utilities. The Open Payments Node.js SDK provides a TypeScript client for wallet-address, resource-server and authorization-server APIs in the Open Payments standard. The PayPal TypeScript SDK exposes Orders, Payments, Vault, Transaction Search and Subscriptions API controllers. The XRPL JavaScript SDK supports XRP Ledger account operations, transaction submission, payment paths, subscriptions and ledger queries. The Stellar JavaScript and Go SDKs provide Horizon and Stellar RPC clients, transaction construction/signing and ledger data utilities. These source mirrors are not connected to customer banking flows by this commit.
