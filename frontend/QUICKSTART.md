# Frontend Quick Start Guide

## Prerequisites

- Node.js 18+ installed
- npm or yarn installed
- Backend API running (see backend README)

## Installation & Setup

### 1. Install Dependencies

```bash
cd /Users/orharazi/traslateFiles/frontend
npm install
```

This will install all required packages:
- Next.js 14
- React 18
- TypeScript
- Tailwind CSS
- React Query
- Socket.io Client
- Axios
- React Dropzone

### 2. Environment Configuration

The `.env.local` file is already configured for development:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=http://localhost:8000
NODE_ENV=development
```

**Note**: If your backend runs on a different port, update these URLs.

### 3. Start Development Server

```bash
npm run dev
```

The application will start on **http://localhost:3000**

### 4. Open in Browser

Navigate to: **http://localhost:3000**

---

## Using the Application

### Upload Flow

1. **Select File**
   - Drag and drop a file into the upload area
   - Or click to browse and select a file
   - Supported formats: PPTX, PDF, DOCX, MP3, WAV, M4A

2. **Choose Languages**
   - Select source language (language of your document)
   - Select target language (language to translate to)
   - Use the search box to find languages quickly

3. **Start Translation**
   - Click "Translate File" button
   - Upload begins immediately

4. **Monitor Progress**
   - View real-time progress bar
   - See current processing stage
   - Check job status

5. **Download Result**
   - Click "Download Translated File" when complete
   - File saves with "_translated" suffix

6. **Translate Another**
   - Click "Translate Another File" to reset

---

## Verification Checklist

After starting the application, verify:

- [ ] Page loads without errors
- [ ] File upload area is visible
- [ ] Language dropdowns show 50+ languages
- [ ] Drag and drop works
- [ ] File validation shows errors for invalid files
- [ ] Upload button is disabled until all fields are filled

---

## Troubleshooting

### Port Already in Use

If port 3000 is in use:

```bash
# Option 1: Kill the process using port 3000
lsof -ti:3000 | xargs kill

# Option 2: Use a different port
npm run dev -- -p 3000
```

### Cannot Connect to Backend

**Error**: "No response from server"

**Solution**:
1. Verify backend is running: `http://localhost:8000`
2. Check backend health: `http://localhost:8000/api/v1/health`
3. Update `.env.local` if backend uses different port

### WebSocket Not Connecting

**Error**: "Reconnecting..."

**Solution**:
1. Check if backend WebSocket server is running
2. Verify `NEXT_PUBLIC_WS_URL` in `.env.local`
3. Check browser console for detailed errors

### File Upload Fails

**Error**: "Upload failed"

**Solution**:
1. Check file size (max 100MB for documents, 500MB for audio)
2. Verify file type is supported
3. Check network connection
4. Look at browser console for details

### Build Errors

**Error**: Build fails

**Solution**:
```bash
# Clear build cache
rm -rf .next

# Delete node_modules
rm -rf node_modules

# Reinstall dependencies
npm install

# Try building again
npm run build
```

---

## Available Scripts

```bash
# Development
npm run dev          # Start dev server (hot reload)

# Production
npm run build        # Build for production
npm run start        # Start production server

# Code Quality
npm run lint         # Run ESLint
npm run type-check   # Run TypeScript compiler

# Testing (when implemented)
npm run test         # Run tests
npm run test:watch   # Run tests in watch mode
npm run test:coverage # Generate coverage report
```

---

## Project Structure

```
frontend/
├── src/
│   ├── app/              # Next.js pages
│   ├── components/       # React components
│   ├── hooks/           # Custom hooks
│   ├── services/        # API services
│   ├── types/           # TypeScript types
│   └── utils/           # Utility functions
├── public/              # Static files
├── .env.local           # Environment variables
└── package.json         # Dependencies
```

---

## Development Tips

### Hot Reload

The development server supports hot module replacement (HMR). Changes to files will automatically refresh the browser.

### TypeScript

All files use TypeScript. The compiler will show errors in:
- Terminal (during development)
- VSCode (with TypeScript extension)
- Browser console (runtime errors)

### Tailwind CSS

Use Tailwind utility classes for styling:
```tsx
<div className="p-4 bg-blue-500 rounded-lg">
  Content
</div>
```

### API Integration

All API calls go through `/src/services/api.ts`:
```typescript
import { uploadFile } from '@/services/api';

const result = await uploadFile(file, 'en', 'es');
```

### Custom Hooks

Use hooks for common functionality:
```typescript
import { useFileUpload } from '@/hooks/useFileUpload';

const { uploadFile, isLoading, error } = useFileUpload();
```

---

## Testing the Application

### Manual Testing Checklist

1. **File Upload**
   - [ ] Drag and drop works
   - [ ] Click to browse works
   - [ ] Invalid file types are rejected
   - [ ] Large files are rejected
   - [ ] Selected file shows preview

2. **Language Selection**
   - [ ] Both dropdowns open
   - [ ] Search filters languages
   - [ ] Selected language displays
   - [ ] Can select same language (but validation prevents)

3. **Upload Process**
   - [ ] Button disabled when form incomplete
   - [ ] Loading indicator shows during upload
   - [ ] Error messages display on failure
   - [ ] Success redirects to progress view

4. **Progress Tracking**
   - [ ] Progress bar updates
   - [ ] Percentage shows correctly
   - [ ] Stage updates in real-time
   - [ ] Status changes (pending → processing → completed)

5. **Download**
   - [ ] Download button appears when complete
   - [ ] File downloads with correct name
   - [ ] Success message displays
   - [ ] Can translate another file

---

## Next Steps

Once the frontend is running successfully:

1. **Test with Backend**
   - Upload a small file
   - Monitor progress
   - Download result
   - Verify translation quality

2. **Test Error Scenarios**
   - Upload invalid file
   - Test with backend offline
   - Test with network issues

3. **Customize** (optional)
   - Update colors in `tailwind.config.js`
   - Add more languages in `src/utils/constants.ts`
   - Customize UI text

4. **Deploy**
   - Build for production: `npm run build`
   - Deploy to Vercel, Netlify, or other platforms

---

## Support

For issues or questions:
1. Check browser console for errors
2. Check terminal output
3. Review `/Users/orharazi/traslateFiles/FRONTEND_IMPLEMENTATION.md`
4. Check main README at `/Users/orharazi/traslateFiles/README.md`

---

## Quick Commands Reference

```bash
# Install
npm install

# Development
npm run dev

# Build
npm run build

# Production
npm run start

# Clean
rm -rf .next node_modules

# Reinstall
npm install
```

---

**Ready to start!** Run `npm run dev` and open http://localhost:3000
