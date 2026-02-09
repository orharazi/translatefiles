Test translation between two languages. Accept two arguments: source language and target language.

Example usage:
- /test-translation en es (English to Spanish)
- /test-translation fr de (French to German)

Steps:
1. Verify ANTHROPIC_API_KEY is set in environment
2. Create a sample text in the source language
3. Use the Claude API translator to translate the text
4. Display both original and translated text
5. Show translation statistics (tokens used, time taken)
6. Test batch processing with a longer text
7. Verify context preservation between chunks

Provide:
- Original text
- Translated text
- Quality assessment
- API usage stats (tokens, cost estimate)
- Performance metrics
- Any errors or warnings
