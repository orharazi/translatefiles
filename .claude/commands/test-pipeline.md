Run the complete translation pipeline on a file. Accept one argument: path to the test file.

Example usage:
- /test-pipeline tests/fixtures/sample.pptx
- /test-pipeline ~/Documents/test.pdf

Steps:
1. Validate the file exists and is a supported type
2. Display file information (type, size, estimated processing time)
3. Run the complete pipeline:
   - Parse the file
   - Extract content
   - Translate content (use a sample target language like Spanish)
   - Reconstruct the file
   - Save output
4. Compare input and output files (structure preserved?)
5. Display detailed logs of each step
6. Show timing for each pipeline stage

Provide:
- Pipeline status for each stage
- Output file location
- Before/after comparison
- Total processing time
- Memory usage
- Any errors or warnings
- Suggestions for optimization

If the file is large, ask user for confirmation before processing due to API costs.
