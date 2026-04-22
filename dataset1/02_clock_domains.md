# Clock Domain Crossing (CDC)
A Clock Domain Crossing occurs when a data signal is transferred from a system driven by one clock to a system driven by a completely different, asynchronous clock.

Because the two clocks are not synchronized, it is very common for the data signal to transition exactly during the active edge of the receiving clock. Therefore, Clock Domain Crossing directly causes Setup and Hold Time violations. This leads to system failures and data loss.