import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import ToolPanel from './ToolPanel';
import { discoverTools, toolHistory } from '../api/tools';

vi.mock('../api/tools', () => ({ discoverTools: vi.fn(), toolHistory: vi.fn() }));
beforeEach(() => vi.clearAllMocks());
it('displays actual transport, tool categories and sanitized execution audit', async () => {
  discoverTools.mockResolvedValue({ tools: [{ name: 'restart_simulated_service', category: 'simulated_remediation', input_schema: {} }] });
  toolHistory.mockResolvedValue({ status: 'disconnected_after_session', events: [{ incident_id: '12345678', agent: 'execution', tool: 'restart_simulated_service', arguments: { plan_version: 2 }, status: 'ok', duration_ms: 5, approved_version: 2, timestamp: 'today' }] });
  render(<ToolPanel />);
  fireEvent.click(screen.getByRole('button'));
  await waitFor(() => expect(screen.getByText(/disconnected_after_session/)).toBeInTheDocument());
  expect(screen.getByText('simulated_remediation')).toBeInTheDocument();
  expect(screen.getByText('5 ms')).toBeInTheDocument();
  expect(screen.getByText(/Actual local MCP communication/)).toBeInTheDocument();
});
it('shows MCP connection failure without claiming a connection', async () => {
  discoverTools.mockRejectedValue(new Error('mcp_connection_or_timeout_failure'));
  render(<ToolPanel />);
  fireEvent.click(screen.getByRole('button'));
  expect(await screen.findByRole('alert')).toHaveTextContent('mcp_connection_or_timeout_failure');
  expect(toolHistory).not.toHaveBeenCalled();
});
