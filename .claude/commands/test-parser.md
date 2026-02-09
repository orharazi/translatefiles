Test a specific file parser. Accept one argument: the file type to test (pptx, pdf, docx, or audio).

Example usage:
- /test-parser pptx
- /test-parser pdf
- /test-parser docx
- /test-parser audio

Steps:
1. Check if the specified parser exists
2. Look for sample files in tests/fixtures/
3. Run the parser on the sample file
4. Display extracted content summary (text length, structure info)
5. Show any parsing errors or warnings
6. If no sample file exists, offer to create one or use a user-provided file

Provide:
- Parser status (working/failing)
- Extracted content statistics
- Performance metrics (time taken)
- Suggestions for improvements if issues found
