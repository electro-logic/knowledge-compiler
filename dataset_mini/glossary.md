**Setup Time**: The minimum time a data signal must be stable before the active clock edge for the flip-flop to reliably capture it.
**Hold Time**: The minimum time a data signal must remain stable after the active clock edge for the flip-flop to reliably capture it.
**Metastability**: A failure mode where a flip-flop enters an unstable "in-between" voltage state due to a setup/hold violation, causing unpredictable downstream behavior.
**Clock Domain**: A group of logic clocked by the same signal.
**Clock Domain Crossing (CDC)**: Passing a signal from one clock domain to another asynchronous domain. This is the primary source of metastability.
**Synchronizer**: A circuit that dramatically reduces the probability of metastability when crossing domains.
**Two-Flip-Flop Synchronizer**: A specific synchronizer using two cascaded flip-flops in the destination domain. This pattern directly fixes CDC-induced metastability.
**Gray Code**: A binary encoding where consecutive values differ by exactly one bit. Prevents multi-bit CDC data corruption when crossing counter signals between asynchronous domains.
**Asynchronous FIFO**: Standard pattern for multi-bit data crossing between asynchronous clock domains using Gray-coded pointers through synchronizers.
**Isolation Cell**: Clamps a power-gated domain's outputs to a known logic level before shutdown, preventing X-propagation into always-on logic.
**Retention Register**: A flip-flop with a secondary always-on supply that preserves state across a power-gating event.
