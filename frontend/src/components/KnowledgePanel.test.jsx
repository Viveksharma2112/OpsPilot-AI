import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import KnowledgePanel from './KnowledgePanel';
import { deleteKnowledge, getRuntime, ingestKnowledge, listKnowledge, searchKnowledge, seedKnowledge } from '../api/knowledge';

vi.mock('../api/knowledge', () => ({
  getRuntime: vi.fn(), listKnowledge: vi.fn(), seedKnowledge: vi.fn(),
  ingestKnowledge: vi.fn(), searchKnowledge: vi.fn(), deleteKnowledge: vi.fn(),
}));
beforeEach(() => {
  vi.resetAllMocks();
  getRuntime.mockResolvedValue({ provider: 'deterministic_mock', mode: 'deterministic_mock', model: 'rules', usage: {} });
  listKnowledge.mockResolvedValue([]);
});

it('shows explicit provider mode and ingests bundled runbooks', async () => {
  render(<KnowledgePanel />);
  expect(await screen.findByText(/deterministic_mock · deterministic_mock/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Load bundled runbooks' }));
  await waitFor(() => expect(seedKnowledge).toHaveBeenCalledOnce());
});

it('displays live mode without claiming real remediation', async () => {
  getRuntime.mockResolvedValue({ provider: 'gemini', mode: 'live_llm', model: 'gemini-3.5-flash-lite', usage: { total_tokens: 12 } });
  render(<KnowledgePanel />);
  expect(await screen.findByText(/gemini · live_llm/)).toBeInTheDocument();
  expect(screen.getByText(/remediation is still simulated/)).toBeInTheDocument();
});

it('surfaces knowledge failures', async () => {
  seedKnowledge.mockRejectedValue(new Error('Local embedding unavailable'));
  render(<KnowledgePanel />);
  await screen.findByText(/deterministic_mock · deterministic_mock/);
  fireEvent.click(screen.getByRole('button', { name: 'Load bundled runbooks' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Local embedding unavailable');
});

it('searches references and deletes a document', async () => {
  listKnowledge.mockResolvedValue([{ document_id: 'cpu-guide', title: 'CPU guide', scenario: 'high_cpu', chunks: 2 }]);
  searchKnowledge.mockResolvedValue([{ id: 'source-1', title: 'CPU source', text: 'Evidence text', distance: 0.1 }]);
  render(<KnowledgePanel />);
  await screen.findByText(/CPU guide · high_cpu/);
  fireEvent.click(screen.getByText('Search or ingest a runbook'));
  fireEvent.click(screen.getByRole('button', { name: 'Search references' }));
  expect(await screen.findByText('Evidence text')).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole('button', { name: 'Delete CPU guide' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Delete CPU guide' }));
  await waitFor(() => expect(deleteKnowledge).toHaveBeenCalledWith('cpu-guide'));
});

it('submits a custom document without changing provider selection', async () => {
  render(<KnowledgePanel />);
  await screen.findByText(/deterministic_mock · deterministic_mock/);
  fireEvent.click(screen.getByText('Search or ingest a runbook'));
  fireEvent.change(screen.getByLabelText('Runbook content'), { target: { value: 'CPU overload requires evidence and human approved simulation.' } });
  fireEvent.click(screen.getByRole('button', { name: 'Ingest runbook' }));
  await waitFor(() => expect(ingestKnowledge).toHaveBeenCalledWith(expect.objectContaining({ scenario: 'high_cpu', document_id: 'custom-runbook' })));
});
