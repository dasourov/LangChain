import React from 'react';
import Markdown from 'markdown-to-jsx';
import { Search, BrainCircuit, Type } from 'lucide-react';

type Props = {
  role: 'search' | 'analyzer' | 'writer';
  content: string;
};

export const MessageCard: React.FC<Props> = ({ role, content }) => {
  const isSearch = role === 'search';
  const isAnalyze = role === 'analyzer';
  const isWrite = role === 'writer';

  let roleName = '';
  let Icon = Search;

  if (isSearch) { roleName = 'Search Agent'; Icon = Search; }
  else if (isAnalyze) { roleName = 'Analyzer & Critic Agent'; Icon = BrainCircuit; }
  else if (isWrite) { roleName = 'Writer Agent'; Icon = Type; }

  return (
    <div className={`dashboard-card card-${role}`}>
      <div className="card-header">
        <Icon size={20} />
        <span>{roleName}</span>
      </div>
      <div className="card-body" style={{ maxHeight: '350px', overflowY: 'auto', paddingRight: '0.5rem' }}>
        <Markdown>{content}</Markdown>
      </div>
    </div>
  );
};
