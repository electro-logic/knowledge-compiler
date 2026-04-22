# The Two-Flip-Flop Synchronizer Pattern
To safely pass single-bit signals between asynchronous clock domains, engineers use a design pattern known as the Two-Flip-Flop Synchronizer. 

The problem is that a signal from a different clock domain might cause the first receiving flip-flop to become metastable. The solution is to chain two flip-flops together on the receiving clock domain. The first flip-flop might go metastable, but it will almost always settle to a stable state before the second clock edge hits the second flip-flop. The Two-Flip-Flop Synchronizer fixes metastability.