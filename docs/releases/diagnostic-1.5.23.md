# TSUN Local Diagnostic 1.5.23

The Windows diagnostic and full Python package share version 1.5.23. The single-file capture tool is version 2.9.2.

- When Tuya status returns no usable datapoints, the diagnostic tries the next supported LAN version. The report distinguishes transport reachability from a successful status read.
- When discovery finds conflicting TSUN monitor identities on a host with a Tuya endpoint, the diagnostic asks for the monitor serial.
- When several verified captures match fewer declared inverters of the same power, the reports remain unidentified. Reprocessing reports with an expanded inventory or discovery batch updates their automatic assignments.
