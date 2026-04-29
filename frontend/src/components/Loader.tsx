import React from 'react';

interface LoaderProps {
  status: string;
}

export const Loader: React.FC<LoaderProps> = ({ status }) => {
  return (
    <div className="loader-wrapper">
      <div className="loader-container">
        <div className="loader-dot" />
        <div className="loader-dot" />
        <div className="loader-dot" />
        <span className="status-text">{status}</span>
      </div>
    </div>
  );
};
