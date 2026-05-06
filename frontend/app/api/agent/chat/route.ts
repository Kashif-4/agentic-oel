import { NextRequest, NextResponse } from 'next/server';
import { spawn } from 'child_process';
import path from 'path';

const AGENT_DIR = path.join(process.cwd(), '..', 'backend', 'agent');
const PYTHON = path.join(process.cwd(), '..', 'backend', 'venv', 'Scripts', 'python.exe');

function runAgentScript(script: string, inputData: object): Promise<string> {
  return new Promise((resolve, reject) => {
    const proc = spawn(PYTHON, ['-W', 'ignore', '-c', `
import sys, os, json, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, r'${AGENT_DIR.replace(/\\/g, '\\\\')}')
os.chdir(r'${AGENT_DIR.replace(/\\/g, '\\\\')}')

input_data = json.loads(sys.argv[1])
${script}
`, JSON.stringify(inputData)], {
      cwd: AGENT_DIR,
      env: { ...process.env },
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (d: Buffer) => stdout += d.toString());
    proc.stderr.on('data', (d: Buffer) => stderr += d.toString());

    proc.on('close', (code: number) => {
      if (code === 0 || stdout) {
        resolve(stdout.trim());
      } else {
        reject(new Error(stderr || 'Agent script failed'));
      }
    });

    // Timeout after 60s
    setTimeout(() => {
      proc.kill();
      reject(new Error('Agent timeout'));
    }, 60000);
  });
}

export async function POST(req: NextRequest) {
  try {
    const { message, thread_id } = await req.json();

    if (!message) {
      return NextResponse.json({ error: 'message is required' }, { status: 400 });
    }

    const result = await runAgentScript(`
from graph import run
import io, sys
buf = io.StringIO()
old_stdout = sys.stdout
sys.stdout = buf
answer = run(input_data['message'], verbose=False)
sys.stdout = old_stdout
print(answer)
`, { message, thread_id: thread_id || 'default' });

    return NextResponse.json({ answer: result });
  } catch (err: unknown) {
    const error = err as Error;
    console.error('[agent/chat]', error.message);
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
}
