import React, { useState } from 'react';
import { MessageCard } from './components/MessageCard';
import { Loader } from './components/Loader';
import { FileDown, Search, BrainCircuit, Type, FileSignature } from 'lucide-react';

type Message = {
  id: string;
  role: 'search' | 'analyzer' | 'writer';
  content: string;
};

type ActiveAgent = 'all' | null;

const API_BASE = 'http://127.0.0.1:8000/api';

function App() {
  const [topic, setTopic] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState('');
  const [isDownloading, setIsDownloading] = useState(false);
  const [revisionCount, setRevisionCount] = useState<number>(0);

  const handleStart = async () => {
    if (!topic.trim()) return;

    setMessages([]);
    setRevisionCount(0);
    setLoading(true);
    setStatus('Agents are collaborating... Searching, Analyzing, and Writing.');

    try {
      const res = await fetch(`${API_BASE}/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic })
      });
      
      if (!res.ok) {
        throw new Error(`API error: ${res.status}`);
      }
      
      const data = await res.json();
      
      setMessages([
        { id: 's', role: 'search', content: data.search_results || 'No search results' },
        { id: 'a', role: 'analyzer', content: data.insights || 'No insights' },
        { id: 'w', role: 'writer', content: data.report || 'No report generated' }
      ]);
      setRevisionCount(data.revision_count || 0);

    } catch (error) {
      console.error(error);
      alert('An error occurred. Make sure the backend multi-agent API is running.');
    } finally {
      setLoading(false);
      setStatus('');
    }
  };

  const downloadPdf = async () => {
    setIsDownloading(true);
    try {
      const reqBody = {
        topic: topic,
        report_text: messages.find(m => m.role === 'writer')?.content || ''
      };

      const res = await fetch(`${API_BASE}/pdf`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(reqBody)
      });

      if (!res.ok) throw new Error("PDF Gen Failed");

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${topic.replace(/\s+/g, '_')}_Report.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error(error);
      alert('Failed to generate PDF. Make sure reportlab is running successfully.');
    } finally {
      setIsDownloading(false);
    }
  };

  const getS = () => messages.find(m => m.role === 'search');
  const getA = () => messages.find(m => m.role === 'analyzer');
  const getW = () => messages.find(m => m.role === 'writer');

  return (
    <>
      <div className="container">
        <h1>AI Research System</h1>
        <p className="subtitle">An autonomous multi-agent pipeline to investigate and compile structured PDFs.</p>

        <div className="input-row">
          <input
            type="text" className="nav-input" placeholder="Enter a Research Topic (e.g. 'Quantum Computing')"
            value={topic} onChange={e => setTopic(e.target.value)} disabled={loading}
            onKeyDown={e => { if (e.key === 'Enter') handleStart(); }}
          />
          <div className="divider"></div>
          <button
            className="start-btn"
            onClick={handleStart}
            disabled={loading || !topic.trim()}
          >
            {loading ? 'Researching...' : 'Initiate Scan'}
          </button>
        </div>

        {/* Dashboard Framework */}
        <div className="dashboard-grid">

          {/* Top Left: Search */}
          <div className="grid-cell">
            {getS() ? (
              <MessageCard role="search" content={getS()!.content} />
            ) : (
              <div className={`skeleton-card ${loading ? 'active-skeleton' : ''}`}>
                {loading ? <Loader status="Researcher Agent Active..." /> : <div className="placeholder"><Search className="icon" /><p>Awaiting Search Agent...</p></div>}
              </div>
            )}
          </div>

          {/* Top Right: Analyze */}
          <div className="grid-cell">
            {getA() ? (
              <MessageCard role="analyzer" content={getA()!.content} />
            ) : (
              <div className={`skeleton-card ${loading ? 'active-skeleton' : ''}`}>
                {loading ? <Loader status="Critic & Analyzer Active..." /> : <div className="placeholder"><BrainCircuit className="icon" /><p>Awaiting Data Analyst...</p></div>}
              </div>
            )}
            {/* Display revision count if available */}
            {!loading && getA() && revisionCount > 0 && (
              <div style={{ marginTop: '0.5rem', fontSize: '0.85rem', color: '#eab308' }}>
                Critic Revisions Required: {revisionCount}
              </div>
            )}
          </div>

          {/* Bottom Left: Writer */}
          <div className="grid-cell">
            {getW() ? (
              <MessageCard role="writer" content={getW()!.content} />
            ) : (
              <div className={`skeleton-card ${loading ? 'active-skeleton' : ''}`}>
                {loading ? <Loader status="Writer Agent Active..." /> : <div className="placeholder"><Type className="icon" /><p>Awaiting Technical Writer...</p></div>}
              </div>
            )}
          </div>

          {/* Bottom Right: Extractor Payload */}
          <div className="grid-cell">
            {!loading && messages.length === 3 ? (
              <div className="pdf-generator-card">
                <FileSignature size={48} color="#0f172a" style={{ marginBottom: '1rem' }} />
                <h3 style={{ fontSize: '1.25rem', marginBottom: '0.5rem', color: '#0f172a' }}>📄 PDF Agent</h3>
                <p style={{ marginBottom: '1.5rem', color: '#64748b', textAlign: 'center', lineHeight: 1.5 }}>
                  Finally, the system generates a PDF report.
                </p>
                <button className="pdf-btn" onClick={downloadPdf} disabled={isDownloading}>
                  <FileDown size={20} />
                  {isDownloading ? 'Building PDF...' : 'Download Final PDF'}
                </button>
              </div>
            ) : (
              <div className="skeleton-card">
                <div className="placeholder" style={{ opacity: 0.5 }}><FileDown className="icon" /><p>Awaiting PDF Agent...</p></div>
              </div>
            )}
          </div>

        </div>
      </div>
    </>
  );
}

export default App;
