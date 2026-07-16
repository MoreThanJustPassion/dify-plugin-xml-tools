# Privacy Policy

## Data collection

This plugin does not collect any user data.

## Data processing

XML content passed to the plugin's tools is processed entirely in memory within
the plugin runtime and discarded when the tool invocation returns.

- No data is transmitted to any external service or third party.
- No data is written to disk or persisted after the invocation.
- No data is logged. Error messages contain parser diagnostics (line and column
  numbers, syntax error text) but are returned only to the caller.
- No credentials are collected or required.

## Network access

The plugin makes no network requests. External entity resolution and network
access are disabled at the parser level (`no_network=True` for lxml,
`disable_entities=True` for xmltodict), so untrusted XML input cannot cause the
plugin to contact any network destination.

## Third parties

None.