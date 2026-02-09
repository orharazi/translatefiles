# File Translation System - Frontend

Modern, responsive Next.js frontend for the AI-powered file translation platform.

## Features

- **File Upload**: Drag-and-drop interface with validation
- **Language Selection**: 50+ languages with search functionality
- **Real-time Progress**: WebSocket-based progress tracking
- **Download Management**: Easy access to translated files
- **Responsive Design**: Mobile-friendly interface
- **Type Safety**: Full TypeScript coverage

## Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript (strict mode)
- **Styling**: Tailwind CSS
- **State Management**: React Query
- **WebSocket**: Socket.io-client
- **HTTP Client**: Axios
- **File Upload**: React Dropzone

## Project Structure

```
frontend/
├── src/
│   ├── app/                    # Next.js App Router
│   │   ├── layout.tsx         # Root layout with providers
│   │   ├── page.tsx           # Main upload page
│   │   ├── providers.tsx      # React Query provider
│   │   └── globals.css        # Global styles
│   ├── components/            # React components
│   │   ├── FileUploader.tsx   # Drag-and-drop upload
│   │   ├── LanguageSelector.tsx # Language selection dropdown
│   │   ├── ProgressTracker.tsx  # Real-time progress display
│   │   └── DownloadButton.tsx   # File download handler
│   ├── hooks/                 # Custom React hooks
│   │   ├── useFileUpload.ts   # File upload logic
│   │   ├── useProgress.ts     # WebSocket progress tracking
│   │   └── useJobStatus.ts    # Job status polling
│   ├── services/              # API services
│   │   └── api.ts            # Axios API client
│   ├── types/                 # TypeScript definitions
│   │   └── index.ts          # Shared types
│   └── utils/                 # Utility functions
│       ├── constants.ts       # App constants
│       └── fileValidation.ts  # File validation logic
├── public/                    # Static assets
├── .env.local                 # Environment variables
├── next.config.js             # Next.js configuration
├── tailwind.config.js         # Tailwind CSS config
├── tsconfig.json              # TypeScript config
└── package.json               # Dependencies

```

## Getting Started

### Prerequisites

- Node.js 18+ and npm/yarn
- Backend API running (see backend README)

### Installation

1. **Install dependencies**:
   ```bash
   npm install
   # or
   yarn install
   ```

2. **Set up environment variables**:
   ```bash
   cp .env.local.example .env.local
   ```

   Edit `.env.local`:
   ```env
   NEXT_PUBLIC_API_URL=http://localhost:8000
   NEXT_PUBLIC_WS_URL=http://localhost:8000
   ```

3. **Run development server**:
   ```bash
   npm run dev
   # or
   yarn dev
   ```

4. **Open browser**:
   Navigate to [http://localhost:3000](http://localhost:3000)

## Development

### Available Scripts

```bash
npm run dev        # Start development server
npm run build      # Build for production
npm run start      # Start production server
npm run lint       # Run ESLint
npm run test       # Run tests
```

### Code Style

- **TypeScript**: Strict mode enabled
- **ESLint**: Next.js recommended rules
- **Naming Conventions**:
  - Components: PascalCase
  - Functions/variables: camelCase
  - Constants: UPPER_CASE
  - Files: PascalCase for components, camelCase for utilities

### Component Guidelines

1. **Functional Components**: Use function components with hooks
2. **Type Safety**: All props must have TypeScript interfaces
3. **Error Handling**: Display user-friendly error messages
4. **Loading States**: Show loading indicators for async operations
5. **Accessibility**: Use semantic HTML and ARIA attributes

## Key Features

### File Upload

The `FileUploader` component provides:
- Drag-and-drop functionality
- File type validation (PPTX, PDF, DOCX, MP3, WAV, M4A)
- Size validation (100MB for documents, 500MB for audio)
- Visual feedback and error messages

### Language Selection

The `LanguageSelector` component offers:
- 50+ supported languages
- Search/filter functionality
- Responsive dropdown
- Flag icons for visual identification

### Progress Tracking

The `ProgressTracker` component shows:
- Real-time progress via WebSocket
- Current processing stage
- Job status (pending/processing/completed/failed)
- Detailed job information
- Error messages

### File Download

The `DownloadButton` component handles:
- File download with proper naming
- Success/error feedback
- File information display
- 24-hour expiry notice

## API Integration

### Endpoints Used

```typescript
POST   /api/v1/jobs              # Upload file and create job
GET    /api/v1/jobs/{id}         # Get job details
GET    /api/v1/jobs/{id}/status  # Get job status
GET    /api/v1/jobs/{id}/download # Download translated file
```

### WebSocket Events

```typescript
// Client → Server
subscribe   { job_id: string }    # Subscribe to job updates
unsubscribe { job_id: string }    # Unsubscribe from job

// Server → Client
progress_update { job_id, progress, stage, status }
job_status      { job_id, status, progress, error }
```

## State Management

### React Query

Used for server state management:
- Automatic caching
- Background refetching
- Optimistic updates
- Error handling

### Local State

Component-specific state managed with `useState`:
- File selection
- Language selection
- UI state (loading, errors)

## Styling

### Tailwind CSS

Utility-first CSS framework:
- Responsive design
- Custom color palette
- Component-specific styles
- Dark mode support (optional)

### Design System

- **Colors**: Blue primary, green success, red error, gray neutral
- **Spacing**: Consistent 4px grid
- **Typography**: Inter font family
- **Shadows**: Subtle elevation
- **Borders**: Rounded corners

## Error Handling

### Client-side Validation

- File type checking
- File size validation
- Required field validation
- Language selection validation

### API Error Handling

- Network errors
- Server errors (4xx, 5xx)
- Timeout handling
- Retry logic

### User Feedback

- Toast notifications (future)
- Inline error messages
- Loading indicators
- Success confirmations

## Performance Optimization

- **Code Splitting**: Automatic by Next.js
- **Image Optimization**: Next.js Image component
- **Bundle Size**: Tree shaking and minification
- **Caching**: React Query and service worker (future)

## Testing

### Unit Tests

Test components in isolation:
```bash
npm run test
```

### Integration Tests

Test component interactions:
```bash
npm run test:integration
```

### E2E Tests

Test full user flows (Cypress/Playwright):
```bash
npm run test:e2e
```

## Deployment

### Production Build

```bash
npm run build
npm run start
```

### Docker

```bash
docker build -t translate-files-frontend .
docker run -p 3000:3000 translate-files-frontend
```

### Environment Variables

Set these in production:
```env
NEXT_PUBLIC_API_URL=https://api.yourdomain.com
NEXT_PUBLIC_WS_URL=wss://api.yourdomain.com
NODE_ENV=production
```

## Browser Support

- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

## Troubleshooting

### Common Issues

**Issue**: API connection fails
- **Solution**: Check `NEXT_PUBLIC_API_URL` in `.env.local`
- Ensure backend is running

**Issue**: WebSocket not connecting
- **Solution**: Check `NEXT_PUBLIC_WS_URL` in `.env.local`
- Verify CORS settings on backend

**Issue**: File upload fails
- **Solution**: Check file size and type
- Verify network connection
- Check browser console for errors

**Issue**: Build errors
- **Solution**: Clear `.next` folder and rebuild
- Delete `node_modules` and reinstall

## Future Enhancements

- [ ] Dark mode toggle
- [ ] Multiple file upload
- [ ] Job history page
- [ ] User authentication
- [ ] Custom glossaries
- [ ] Translation memory
- [ ] Drag-and-drop reordering
- [ ] File preview
- [ ] Share translations
- [ ] Export job history

## Contributing

1. Create feature branch
2. Make changes
3. Run linter: `npm run lint`
4. Run tests: `npm run test`
5. Submit pull request

## License

See main project LICENSE

## Support

For issues or questions:
- Check documentation
- Review existing issues
- Create new issue with details
