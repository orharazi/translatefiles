Start the Next.js frontend development server.

Steps:
1. Check if backend is running, warn if not
2. Verify node_modules are installed
3. Check if .env.local exists with required variables
4. Start Next.js dev server:
   - npm run dev (from frontend directory)
5. Wait for compilation to complete
6. Display server information:
   - Local: http://localhost:3000
   - Network: http://[your-ip]:3000
7. Open browser automatically (optional)

Provide:
- Compilation status
- Access URLs
- Instructions to stop server
- Hot reload status
- Any compilation warnings/errors

Monitor for:
- Port conflicts (3000 already in use)
- TypeScript errors
- Missing dependencies
- Build errors

If server fails to start, provide troubleshooting steps:
- Check Node.js version
- Clear .next cache
- Reinstall dependencies
- Check for syntax errors
