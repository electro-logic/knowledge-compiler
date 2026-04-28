### Timing Fundamentals
**Setup Time**: The minimum time a data signal must be stable **before** the active clock edge for the flip-flop to reliably capture it.
**Hold Time**: The minimum time a data signal must remain stable **after** the active clock edge for the flip-flop to reliably capture it.
**Metastability**: A failure mode where a flip-flop enters an unstable "in-between" voltage state due to a setup/hold violation, causing unpredictable downstream behavior.

### Clock Domain Crossing (CDC)
**Clock Domain**: A group of logic clocked by the same signal.
**Clock Domain Crossing (CDC)**: Passing a signal from one clock domain to another asynchronous domain. This is the primary source of metastability.
**Synchronizer**: A circuit (typically a chain of two or more flip-flops) that dramatically reduces the probability of metastability when crossing domains.
**Two-Flip-Flop Synchronizer**: A specific synchronizer implementation using two cascaded flip-flops.
