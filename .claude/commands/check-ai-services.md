Verify connectivity and credentials for all AI services (Claude, Whisper, ElevenLabs).

Steps:
1. Check environment variables:
   - ANTHROPIC_API_KEY
   - OPENAI_API_KEY
   - ELEVENLABS_API_KEY

2. Test Claude API (Anthropic):
   - Make a simple API call
   - Verify authentication
   - Check available models
   - Test rate limits
   - Estimate costs for typical translation

3. Test Whisper API (OpenAI):
   - Make a simple transcription request with a sample audio
   - Verify authentication
   - Check supported languages
   - Test with different audio formats

4. Test ElevenLabs API:
   - Make a simple TTS request
   - Verify authentication
   - List available voices
   - Check supported languages
   - Test voice quality with sample text

5. Display results for each service:
   - Status: ✓ Working / ✗ Failed
   - Response time
   - Available features
   - Rate limits
   - Cost estimates

Provide:
- Summary table of all services
- Any authentication errors
- Suggestions to fix failed services
- Best practices for API usage
- Cost optimization tips
- Rate limit warnings

If any service fails:
- Show specific error message
- Verify API key format
- Check API key permissions
- Suggest checking service status page
- Provide documentation links
