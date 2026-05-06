"use client";

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, Image as ImageIcon, FileText } from 'lucide-react';
import { useParams } from 'next/navigation';

export default function PaperDetail() {
    const params = useParams();
    const paperId = params.id as string;

    const [questions, setQuestions] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        if (!paperId) return;

        const fetchData = async () => {
            try {
                const res = await fetch(`/api/dashboard/papers/${paperId}/questions`);
                const data = await res.json();
                setQuestions(data);
            } catch (error) {
                console.error("Failed to fetch questions:", error);
            } finally {
                setLoading(false);
            }
        };

        fetchData();
    }, [paperId]);

    return (
        <div className="min-h-screen bg-gray-50 flex flex-col">
            <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
                    <div className="flex items-center gap-4">
                        <Link href="/dashboard" className="p-2 hover:bg-gray-100 rounded-full transition-colors">
                            <ArrowLeft className="w-5 h-5 text-gray-600" />
                        </Link>
                        <div>
                            <h1 className="text-xl font-bold text-gray-900">{paperId}</h1>
                            <p className="text-xs text-gray-500">Question Inspector</p>
                        </div>
                    </div>
                </div>
            </header>

            <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
                {loading ? (
                    <div className="text-center py-12 text-gray-500">Loading questions...</div>
                ) : (
                    <div className="space-y-6">
                        {questions.length === 0 ? (
                            <div className="text-center py-12 text-gray-500 bg-white rounded-xl border border-gray-200">
                                No questions found for this paper. Maybe ingestion failed?
                            </div>
                        ) : (
                            questions.map((q: any) => (
                                <div key={q.id} className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden flex flex-col md:flex-row">
                                    {/* Image Section */}
                                    <div className="md:w-1/3 bg-gray-100 border-r border-gray-200 p-4 flex items-center justify-center min-h-[200px]">
                                        {q.image_path ? (
                                            <img
                                                src={q.image_path}
                                                alt={`Q${q.question_number}`}
                                                className="max-w-full max-h-[400px] object-contain rounded shadow-sm"
                                            />
                                        ) : (
                                            <div className="flex flex-col items-center text-gray-400">
                                                <ImageIcon className="w-12 h-12 mb-2" />
                                                <span className="text-sm">No Image</span>
                                            </div>
                                        )}
                                    </div>

                                    {/* Details Section */}
                                    <div className="md:w-2/3 p-6 flex flex-col">
                                        <div className="flex items-center gap-3 mb-4">
                                            <span className="bg-blue-100 text-blue-800 px-3 py-1 rounded-full text-sm font-bold">
                                                Q{q.question_number}
                                            </span>
                                            {q.part && (
                                                <span className="bg-gray-100 text-gray-700 px-3 py-1 rounded-full text-xs font-medium border border-gray-200">
                                                    Part {q.part}
                                                </span>
                                            )}
                                            {q.is_diagram && (
                                                <span className="bg-purple-100 text-purple-800 px-3 py-1 rounded-full text-xs font-medium border border-purple-200">
                                                    Diagram
                                                </span>
                                            )}
                                            <span className="text-xs text-gray-400 ml-auto">Seq: {q.sequence_order}</span>
                                        </div>

                                        <div className="flex-1">
                                            <p className="text-xs font-bold text-gray-500 uppercase tracking-wider mb-2 flex items-center gap-1">
                                                <FileText className="w-3 h-3" /> Description
                                            </p>
                                            <div className="text-sm text-gray-700 bg-gray-50 p-4 rounded-lg border border-gray-100 font-mono whitespace-pre-wrap">
                                                {q.content_description}
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            ))
                        )}
                    </div>
                )}
            </main>
        </div>
    );
}
