import { NextResponse } from 'next/server';
import path from 'path';
import fs from 'fs';

// Serve individual image files from the local extracted_v3 directory
export async function GET(
  request: Request,
  { params }: { params: Promise<{ filename: string }> }
) {
  try {
    const { filename } = await params;
    
    // Sanitize filename - only allow png files with expected naming pattern
    if (!filename.match(/^[a-zA-Z0-9_\-\.]+\.png$/)) {
      return new NextResponse('Invalid filename', { status: 400 });
    }

    const imagePath = path.join(
      process.cwd(),
      '..',
      'backend',
      'data',
      'extracted_v3',
      filename
    );

    console.log('[local-images] Serving:', imagePath);

    if (!fs.existsSync(imagePath)) {
      console.error('[local-images] Not found:', imagePath);
      return new NextResponse('Image not found', { status: 404 });
    }

    const imageBuffer = fs.readFileSync(imagePath);
    
    return new NextResponse(imageBuffer, {
      headers: {
        'Content-Type': 'image/png',
        'Cache-Control': 'public, max-age=3600',
      },
    });
  } catch (err) {
    console.error('[local-images] Error:', err);
    return new NextResponse('Server error', { status: 500 });
  }
}

