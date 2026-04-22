Question 1: The Direct Cause-and-Effect Test

    "What is the primary root cause of metastability, and what specific timing parameters are violated?"

    Why we are asking this: This tests the engine's baseline ability to retrieve a Failure node (Metastability) and traverse a direct 1-hop causes or depends_on edge to find the Concept (Setup and Hold Times).

Question 2: The Multi-Hop Trace Test (The "Why")

    "Explain the chain of events that happens during a Clock Domain Crossing (CDC). How does it eventually lead to unpredictable logic values?"

    Why we are asking this: This is the ultimate test of your BFS pathfinding. The engine needs to stitch together File 2 and File 1. It should trace: Clock Domain Crossing → causes → Setup/Hold Violations → causes → Metastability (which causes unpredictable logic values). Traditional RAG fails this; your graph should nail it.

Question 3: The Pattern Resolution Test (The "Fix")

    "If my system is suffering from data loss due to asynchronous clocks, what specific design pattern should I implement to fix it, and how does it work?"

    Why we are asking this: This tests the engine from the opposite direction. It has to recognize the symptoms (data loss, asynchronous clocks), identify the root problem (Metastability / CDC), and traverse the fixes edge to find the Two-Flip-Flop Synchronizer pattern from File 3.