import { NextRequest, NextResponse } from 'next/server';
import { spawn } from 'child_process';
import path from 'path';

const AGENT_DIR = path.join(process.cwd(), '..', 'backend', 'agent');
const PYTHON = path.join(process.cwd(), '..', 'backend', 'venv', 'Scripts', 'python.exe');

function runPython(code: string, inputData: object): Promise<string> {
  return new Promise((resolve, reject) => {
    const proc = spawn(PYTHON, ['-W', 'ignore', '-c', code, JSON.stringify(inputData)], {
      cwd: AGENT_DIR,
      env: { ...process.env },
    });

    let out = '', err = '';
    proc.stdout.on('data', (d: Buffer) => out += d.toString());
    proc.stderr.on('data', (d: Buffer) => err += d.toString());
    proc.on('close', () => out ? resolve(out.trim()) : reject(new Error(err || 'Failed')));
    setTimeout(() => { proc.kill(); reject(new Error('Timeout')); }, 90000);
  });
}

const AGENT_DIR_ESC = AGENT_DIR.replace(/\\/g, '\\\\');

// POST /api/agent/exam — build an exam paper
export async function POST(req: NextRequest) {
  try {
    const { topics, total_marks, year_filter } = await req.json();

    const query = `Build a ${total_marks}-mark exam paper on ${topics}${year_filter ? ` using questions from ${year_filter}` : ''}`;

    const result = await runPython(`
import sys, os, json, warnings, io
from contextlib import redirect_stdout
warnings.filterwarnings('ignore')
sys.path.insert(0, r'${AGENT_DIR_ESC}')
os.chdir(r'${AGENT_DIR_ESC}')
input_data = json.loads(sys.argv[1])

f = io.StringIO()
with redirect_stdout(f):
    from multi_agent_graph import run_with_trace
    answer = run_with_trace(input_data['query'], save_trace=True)

print(answer)
`, { query });

    return NextResponse.json({ exam: result, query });
  } catch (err: unknown) {
    const error = err as Error;
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
}
