import { NextRequest, NextResponse } from 'next/server';
import { spawn } from 'child_process';
import path from 'path';

const AGENT_DIR = path.join(process.cwd(), '..', 'backend', 'agent');
const PYTHON = path.join(process.cwd(), '..', 'backend', 'venv', 'Scripts', 'python.exe');
const AGENT_DIR_ESC = AGENT_DIR.replace(/\\/g, '\\\\');

function runPython(code: string, inputJson: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const proc = spawn(PYTHON, ['-W', 'ignore', '-c', code, inputJson], {
      cwd: AGENT_DIR,
      env: { ...process.env },
    });
    let out = '', err = '';
    proc.stdout.on('data', (d: Buffer) => out += d.toString());
    proc.stderr.on('data', (d: Buffer) => err += d.toString());
    proc.on('close', () => out ? resolve(out.trim()) : reject(new Error(err || 'Failed')));
    setTimeout(() => { proc.kill(); reject(new Error('Timeout after 90s')); }, 90000);
  });
}

// POST /api/agent/grade
// Body: { paper_id, question_number, student_answer (text or "IMAGE:<base64>") }
export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const { paper_id, question_number, student_answer } = body;

    if (!paper_id || !question_number || !student_answer) {
      return NextResponse.json(
        { error: 'paper_id, question_number, and student_answer are required' },
        { status: 400 }
      );
    }

    const code = `
import sys, os, json, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, r'${AGENT_DIR_ESC}')
os.chdir(r'${AGENT_DIR_ESC}')
input_data = json.loads(sys.argv[1])

from tools import grade_answer
result = grade_answer.invoke({
    'paper_id':        input_data['paper_id'],
    'question_number': int(input_data['question_number']),
    'student_answer':  input_data['student_answer'],
})
print(result)
`;

    const result = await runPython(code, JSON.stringify(body));
    return NextResponse.json({ grading: result });
  } catch (err: unknown) {
    const error = err as Error;
    console.error('[agent/grade]', error.message);
    return NextResponse.json({ error: error.message }, { status: 500 });
  }
}
