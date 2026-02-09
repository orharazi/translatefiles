# Translation Re-generation & Versioning API Guide

## Overview

This guide documents the new API endpoints and versioning system for translation re-generation. The system allows users to:

1. Update individual segment translations by correcting detected language
2. Regenerate complete files with updated translations
3. Maintain multiple versions of translated files
4. Download any version of a translated file

## Architecture Changes

### Database Schema Updates

Three new fields added to the `jobs` table:

```sql
-- JSON array storing version history
versions TEXT

-- Current version number (starts at 1)
current_version INTEGER DEFAULT 1 NOT NULL

-- Count of segments modified since last regeneration
modified_segments_count INTEGER DEFAULT 0 NOT NULL
```

### Version Structure

Each version in the `versions` JSON array contains:

```json
{
  "version": 1,
  "file_path": "/path/to/document_translated_es.docx",
  "file_name": "document_translated_es.docx",
  "created_at": "2024-12-23T10:35:00.000000",
  "modified_segments_count": 0
}
```

## API Endpoints

### 1. Update Segment Translation

**Endpoint**: `PATCH /api/v1/jobs/{job_id}/segments/{segment_id}`

**Purpose**: Update a segment's detected language and re-translate it.

**Request Body**:
```json
{
  "detected_language": "es",
  "force_retranslate": true
}
```

**Response**:
```json
{
  "success": true,
  "segment_id": "seg_abc123_0_5",
  "original_text": "Hello world",
  "translated_text": "Hola mundo",
  "detected_language": "es",
  "language_confidence": 1.0,
  "status": "manually_updated",
  "message": "Segment updated and re-translated successfully"
}
```

**Behavior**:
- Loads segment from `translation_segments.json`
- Updates `detected_source_language` field
- Re-translates using HunyuanTranslator with new source language
- Saves updated segment back to JSON file
- Increments job's `modified_segments_count`
- Marks segment status as `manually_updated`

**Example**:
```bash
curl -X PATCH "http://localhost:8000/api/v1/jobs/abc-123/segments/seg_abc123_0_5" \
  -H "Content-Type: application/json" \
  -d '{
    "detected_language": "fr",
    "force_retranslate": true
  }'
```

---

### 2. Regenerate File from Updated Segments

**Endpoint**: `POST /api/v1/jobs/{job_id}/regenerate`

**Purpose**: Create a new version of the translated file with all updated segments.

**Request**: No body required

**Response**:
```json
{
  "success": true,
  "job_id": "abc-123",
  "version": 2,
  "file_path": "/path/to/document_translated_es_v2.docx",
  "file_name": "document_translated_es_v2.docx",
  "download_url": "/api/v1/jobs/abc-123/download?version=2",
  "modified_segments_count": 3,
  "message": "File regenerated successfully with 3 modified segments"
}
```

**Behavior**:
- Loads all segments from `translation_segments.json`
- Runs appropriate reconstructor (PPTX/PDF/DOCX) with updated segments
- Creates NEW file with version suffix: `{name}_translated_{lang}_v{version}.{ext}`
- Does NOT overwrite existing versions
- Adds version entry to job's `versions` array
- Increments `current_version`
- Resets `modified_segments_count` to 0
- Updates job's `output_path` to point to latest version

**Versioning Rules**:
- Version 1 is the original translation
- Each regeneration creates a new version (v2, v3, etc.)
- All versions are preserved and downloadable
- Latest version becomes the default download

**Example**:
```bash
curl -X POST "http://localhost:8000/api/v1/jobs/abc-123/regenerate"
```

---

### 3. Get Job Details (Updated)

**Endpoint**: `GET /api/v1/jobs/{job_id}`

**Changes**: Response now includes version fields.

**Response**:
```json
{
  "id": "abc-123",
  "file_name": "presentation.pptx",
  "file_type": "pptx",
  "status": "completed",
  "progress": 100.0,
  "versions": [
    {
      "version": 1,
      "file_path": "/path/to/presentation_translated_es.pptx",
      "file_name": "presentation_translated_es.pptx",
      "created_at": "2024-12-23T10:35:00.000000",
      "modified_segments_count": 0
    },
    {
      "version": 2,
      "file_path": "/path/to/presentation_translated_es_v2.pptx",
      "file_name": "presentation_translated_es_v2.pptx",
      "created_at": "2024-12-23T11:15:00.000000",
      "modified_segments_count": 3
    }
  ],
  "current_version": 2,
  "modified_segments_count": 1,
  ...
}
```

**New Fields**:
- `versions`: Array of all file versions
- `current_version`: Latest version number
- `modified_segments_count`: Segments changed since last regeneration

---

### 4. Download File (Updated)

**Endpoint**: `GET /api/v1/jobs/{job_id}/download`

**Changes**: Now supports optional `version` query parameter.

**Query Parameters**:
- `version` (optional): Version number to download (1, 2, 3, etc.)
  - If omitted, downloads the latest version

**Examples**:

```bash
# Download latest version
curl -O "http://localhost:8000/api/v1/jobs/abc-123/download"

# Download version 1 (original)
curl -O "http://localhost:8000/api/v1/jobs/abc-123/download?version=1"

# Download version 2
curl -O "http://localhost:8000/api/v1/jobs/abc-123/download?version=2"
```

**Behavior**:
- Without `version`: Returns latest version (from `job.output_path`)
- With `version`: Looks up file path from `versions` array
- Returns 404 if version doesn't exist
- Preserves all original download features (expiry checks, media types, etc.)

---

## Complete Workflow Example

### Step 1: Upload and Translate Document

```bash
# Upload a document
curl -X POST "http://localhost:8000/api/v1/upload" \
  -F "file=@document.docx" \
  -F "source_language=auto" \
  -F "target_language=es"

# Response: {"job_id": "abc-123", "status": "pending"}
```

### Step 2: Wait for Translation to Complete

```bash
# Poll job status
curl "http://localhost:8000/api/v1/jobs/abc-123/status"

# Response: {"status": "completed", "progress": 100.0}
```

### Step 3: Review Segments

```bash
# Get translation data with segments
curl "http://localhost:8000/api/v1/jobs/abc-123/translation"

# Response includes segments with detected languages:
{
  "segments": [
    {
      "segment_id": "seg_abc123_0_0",
      "original_text": "Hello world",
      "translated_text": "Hola mundo",
      "detected_language": "en",
      "language_confidence": 0.99
    },
    {
      "segment_id": "seg_abc123_0_1",
      "original_text": "Bonjour le monde",
      "translated_text": "Hello world",  // Wrong! Detected as English
      "detected_language": "en",
      "language_confidence": 0.85
    }
  ]
}
```

### Step 4: Correct Misdetected Segment

```bash
# Fix segment that was incorrectly detected as English (should be French)
curl -X PATCH "http://localhost:8000/api/v1/jobs/abc-123/segments/seg_abc123_0_1" \
  -H "Content-Type: application/json" \
  -d '{
    "detected_language": "fr",
    "force_retranslate": true
  }'

# Response:
{
  "success": true,
  "segment_id": "seg_abc123_0_1",
  "original_text": "Bonjour le monde",
  "translated_text": "Buenos días mundo",  // Correctly translated from French to Spanish
  "detected_language": "fr",
  "language_confidence": 1.0,
  "status": "manually_updated"
}
```

### Step 5: Regenerate File with Corrections

```bash
# Create version 2 with corrected translations
curl -X POST "http://localhost:8000/api/v1/jobs/abc-123/regenerate"

# Response:
{
  "success": true,
  "job_id": "abc-123",
  "version": 2,
  "file_name": "document_translated_es_v2.docx",
  "download_url": "/api/v1/jobs/abc-123/download?version=2",
  "modified_segments_count": 1,
  "message": "File regenerated successfully with 1 modified segments"
}
```

### Step 6: Download Versions

```bash
# Download original (version 1)
curl -O "http://localhost:8000/api/v1/jobs/abc-123/download?version=1"

# Download corrected version (version 2) - also the default now
curl -O "http://localhost:8000/api/v1/jobs/abc-123/download?version=2"
# OR simply:
curl -O "http://localhost:8000/api/v1/jobs/abc-123/download"
```

---

## File Storage Structure

```
user-generated-data/processed/{job_id}/
├── translation_segments.json          # All segments with translations
├── extraction_manifest.json           # Original document structure
├── document_translated_es.docx        # Version 1 (original)
├── document_translated_es_v2.docx     # Version 2 (regenerated)
└── document_translated_es_v3.docx     # Version 3 (if regenerated again)
```

---

## Error Handling

### Common Errors

**1. Segment Update - Job Not Completed**
```json
{
  "code": "JOB_NOT_COMPLETED",
  "message": "Job has no output path",
  "details": "Translation must be completed before updating segments"
}
```

**2. Segment Update - Segment Not Found**
```json
{
  "code": "SEGMENT_NOT_FOUND",
  "message": "Segment seg_abc123_0_999 not found",
  "details": "Available segments: 15"
}
```

**3. File Regeneration - Missing Manifest**
```json
{
  "code": "MANIFEST_NOT_FOUND",
  "message": "Extraction manifest not found",
  "details": "Cannot regenerate without original document structure"
}
```

**4. Download - Version Not Found**
```json
{
  "code": "VERSION_NOT_FOUND",
  "message": "Version 5 not found",
  "details": "Available versions: [1, 2, 3]"
}
```

---

## Backwards Compatibility

### Legacy Jobs (Created Before Versioning)

Jobs created before versioning will work seamlessly:

- `versions` field will be `null`
- `current_version` defaults to `1`
- `modified_segments_count` defaults to `0`
- Version 1 is auto-created when job completes
- Download without version parameter works as before
- Download with version parameter will return "NO_VERSIONS" error for old jobs

### Migration

Run the migration script to add new fields to existing database:

```bash
cd /Users/orharazi/traslateFiles/backend
python3 migrate_add_versioning.py
```

Output:
```
✓ Migration completed successfully!
New schema has 23 columns
```

---

## Testing Guide

### 1. Test Segment Update

```bash
# Prerequisites: Have a completed translation job
JOB_ID="your-job-id"
SEGMENT_ID="seg_abc123_0_0"  # Get from /jobs/{job_id}/translation

# Update segment language and re-translate
curl -X PATCH "http://localhost:8000/api/v1/jobs/${JOB_ID}/segments/${SEGMENT_ID}" \
  -H "Content-Type: application/json" \
  -d '{
    "detected_language": "es",
    "force_retranslate": true
  }'

# Expected: 200 OK with updated segment
# Verify: modified_segments_count incremented
curl "http://localhost:8000/api/v1/jobs/${JOB_ID}" | jq '.modified_segments_count'
```

### 2. Test File Regeneration

```bash
# Regenerate file after updating segments
curl -X POST "http://localhost:8000/api/v1/jobs/${JOB_ID}/regenerate"

# Expected: 200 OK with version 2 info
# Verify: New file created with _v2 suffix
# Verify: modified_segments_count reset to 0
```

### 3. Test Version Download

```bash
# Download version 1 (original)
curl -o "original.docx" \
  "http://localhost:8000/api/v1/jobs/${JOB_ID}/download?version=1"

# Download version 2 (regenerated)
curl -o "updated.docx" \
  "http://localhost:8000/api/v1/jobs/${JOB_ID}/download?version=2"

# Download latest (should be version 2)
curl -o "latest.docx" \
  "http://localhost:8000/api/v1/jobs/${JOB_ID}/download"

# Verify: All three files exist
ls -lh original.docx updated.docx latest.docx
```

### 4. Test Invalid Operations

```bash
# Test non-existent segment
curl -X PATCH "http://localhost:8000/api/v1/jobs/${JOB_ID}/segments/invalid_segment" \
  -H "Content-Type: application/json" \
  -d '{"detected_language": "es", "force_retranslate": true}'
# Expected: 404 SEGMENT_NOT_FOUND

# Test non-existent version
curl "http://localhost:8000/api/v1/jobs/${JOB_ID}/download?version=999"
# Expected: 404 VERSION_NOT_FOUND

# Test regenerate on incomplete job
PENDING_JOB="some-pending-job-id"
curl -X POST "http://localhost:8000/api/v1/jobs/${PENDING_JOB}/regenerate"
# Expected: 400 JOB_NOT_COMPLETED
```

### 5. Integration Test: Complete Workflow

```bash
#!/bin/bash
# Complete workflow test script

# 1. Upload file
JOB_ID=$(curl -s -X POST "http://localhost:8000/api/v1/upload" \
  -F "file=@test.docx" \
  -F "target_language=es" | jq -r '.job_id')

echo "Created job: $JOB_ID"

# 2. Wait for completion
while [ "$(curl -s http://localhost:8000/api/v1/jobs/$JOB_ID/status | jq -r '.status')" != "completed" ]; do
  echo "Waiting for translation..."
  sleep 5
done

echo "Translation completed"

# 3. Get segments
SEGMENT_ID=$(curl -s "http://localhost:8000/api/v1/jobs/$JOB_ID/translation" | jq -r '.segments[0].segment_id')
echo "First segment: $SEGMENT_ID"

# 4. Update segment
curl -X PATCH "http://localhost:8000/api/v1/jobs/$JOB_ID/segments/$SEGMENT_ID" \
  -H "Content-Type: application/json" \
  -d '{"detected_language": "fr", "force_retranslate": true}'

echo "Segment updated"

# 5. Regenerate file
curl -X POST "http://localhost:8000/api/v1/jobs/$JOB_ID/regenerate"
echo "File regenerated"

# 6. Download both versions
curl -o "v1.docx" "http://localhost:8000/api/v1/jobs/$JOB_ID/download?version=1"
curl -o "v2.docx" "http://localhost:8000/api/v1/jobs/$JOB_ID/download?version=2"

echo "Downloaded both versions"
ls -lh v1.docx v2.docx
```

---

## Implementation Notes

### Key Design Decisions

1. **Versioning Strategy**: Incremental versions (1, 2, 3...) rather than timestamps
   - Easier to understand
   - Simple ordering
   - Clear "latest" concept

2. **File Naming**: `{name}_translated_{lang}_v{version}.{ext}`
   - Version 1 has no suffix for backwards compatibility
   - Subsequent versions have _v2, _v3, etc.
   - Language code included for clarity

3. **Storage Strategy**: Keep all versions
   - Disk is cheap
   - Users may want to compare
   - No risk of losing data
   - Standard expiry applies to all versions

4. **JSON Column for Versions**: SQLite TEXT + JSON
   - Simple implementation
   - No need for separate versions table
   - Easy to query and update
   - Compatible with both SQLite and PostgreSQL

5. **Modified Segments Counter**: Tracks changes between regenerations
   - Tells users if regeneration is needed
   - Resets to 0 after each regeneration
   - Helps with UX (show "3 changes pending")

### Performance Considerations

- **Segment Updates**: Fast (single file I/O + API call)
- **File Regeneration**: Same speed as original translation reconstruction
- **Version Storage**: Minimal impact (documents are small)
- **Download Performance**: No change (direct file serving)

### Future Enhancements

Potential improvements for Phase 2:

1. **Diff Viewing**: Show what changed between versions
2. **Bulk Segment Updates**: Update multiple segments at once
3. **Undo/Redo**: Revert to previous segment translations
4. **Version Notes**: Add custom descriptions to versions
5. **Automatic Regeneration**: Auto-regenerate after N segment changes
6. **Version Comparison**: Side-by-side view of versions
7. **Selective Regeneration**: Regenerate only changed pages/slides

---

## API Reference Summary

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/jobs/{job_id}/segments/{segment_id}` | PATCH | Update segment and re-translate |
| `/api/v1/jobs/{job_id}/regenerate` | POST | Create new file version |
| `/api/v1/jobs/{job_id}` | GET | Get job details (includes versions) |
| `/api/v1/jobs/{job_id}/download` | GET | Download file (supports ?version=N) |
| `/api/v1/jobs/{job_id}/translation` | GET | Get segments with detected languages |

---

## Support

For issues or questions:
- Check logs: `backend/logs/`
- Inspect database: `sqlite3 backend/app.db`
- Review segments: `user-generated-data/processed/{job_id}/translation_segments.json`
- Check versions: `curl http://localhost:8000/api/v1/jobs/{job_id} | jq '.versions'`

---

## Changelog

### Version 1.0.0 (2024-12-24)

**Added:**
- PATCH endpoint for segment language correction and re-translation
- POST endpoint for file regeneration with versioning
- Version tracking in Job model (versions, current_version, modified_segments_count)
- Version support in download endpoint
- Database migration script
- Comprehensive API documentation

**Modified:**
- Job model: Added 3 new fields
- GET /jobs/{job_id}: Returns version info
- GET /jobs/{job_id}/download: Supports ?version query parameter
- Translation pipeline: Initializes version 1 on job completion

**Technical Details:**
- Files modified: 7
- Database columns added: 3
- New API endpoints: 2
- Lines of code: ~800
- Backwards compatible: Yes
