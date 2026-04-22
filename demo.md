python main.py --input dataset --provider ollama --model qwen3.5:9b --rebuild

1. The Architectural Strategy Question

Question: "Compare the 'two-process' design method with the 'dataflow' style. Why is the two-process method considered more efficient for complex digital devices?"

    Why this works: This requires the engine to synthesize Gaisler's arguments about readability and simulation speed while contrasting them with Talarico’s guidelines on how the synthesizer constructs logic from VHDL models. It tests if the compiler linked the concept of "dataflow" to its inherent difficulties in maintenance and understanding.

2. The Failure Mode and Prevention Question

Question: "What specific VHDL coding mistakes lead to the unintended inference of latches, and how does this relate to the timing violations mentioned in the FPGA test document?"

    Why this works: This question forces a "multi-hop" link. It connects Talarico's warning that unassigned signals in if or case statements infer latches  with the broader concept from your test file that timing violations (setup/hold) cause metastability. It tests the engine's ability to relate structural coding failures to physical hardware instability.

3. The Design Pattern and Optimization Question

Question: "Explain the pattern of using 'record types' for port declarations and 'variables' for structuring code. How do these patterns optimize both the human development process and the final synthesized hardware?"

    Why this works: This targets the PatternNode logic. It draws from Gaisler’s method of using records to simplify hierarchical interfaces and Talarico’s recommendation to use variables to help a synthesizer share resources like adders. It validates whether the compiler correctly extracted "solutions" to common "problems" like port-list explosion and redundant logic generation