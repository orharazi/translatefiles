Check the status of a translation job. Accept one argument: the job ID.

Example usage:
- /check-job abc-123-def-456

Steps:
1. Verify the job ID format is valid
2. Query the job database or API for job information
3. Display detailed job status:
   - Job ID
   - File name and type
   - Source and target languages
   - Current status (pending, processing, completed, failed)
   - Progress percentage
   - Created at / Updated at timestamps
   - Estimated time remaining
   - Current pipeline stage
4. If completed, show download link and expiry time
5. If failed, show error details and retry option
6. Display processing logs if available

Provide:
- Complete job information
- Visual progress indicator
- Actionable next steps (download, retry, cancel)
- Troubleshooting tips if job is stuck or failed
