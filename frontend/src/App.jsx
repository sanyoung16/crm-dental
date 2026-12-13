import { useState, useEffect, useCallback } from 'react';

const API = 'http://localhost:8000/api/requests';
const STATUSES = ['New', 'In Progress', 'Completed'];

const statusColors = {
  'New': 'bg-blue-100 text-blue-700 border-blue-300',
  'In Progress': 'bg-amber-100 text-amber-700 border-amber-300',
  'Completed': 'bg-green-100 text-green-700 border-green-300',
};

function App() {
  const [requests, setRequests] = useState([]);
  const [clientName, setClientName] = useState('');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [requestText, setRequestText] = useState('');
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(() => new Set());

  const loadRequests = useCallback(async () => {
    try {
      const response = await fetch(API);
      const data = await response.json();
      setRequests(data.requests || []);
    } catch (error) {
      console.error('Load error:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRequests();
  }, [loadRequests]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!clientName.trim() || !phoneNumber.trim() || !requestText.trim()) return;

    try {
      await fetch(API, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          client_name: clientName.trim(),
          phone_number: phoneNumber.trim(),
          request_text: requestText.trim(),
        }),
      });
      setClientName('');
      setPhoneNumber('');
      setRequestText('');
      loadRequests();
    } catch (error) {
      console.error('Create error:', error);
    }
  };

  const handleStatusChange = async (id, status) => {
    try {
      await fetch(`${API}/${id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      });
      loadRequests();
    } catch (error) {
      console.error('Status update error:', error);
    }
  };

  const handleDelete = async (id) => {
    try {
      await fetch(`${API}/${id}`, { method: 'DELETE' });
      loadRequests();
    } catch (error) {
      console.error('Delete error:', error);
    }
  };

  const handleGenerateReply = async (id) => {
    setGenerating((prev) => new Set(prev).add(id));
    try {
      await fetch(`${API}/${id}/generate_reply`, { method: 'POST' });
      loadRequests();
    } catch (error) {
      console.error('Generate reply error:', error);
    } finally {
      setGenerating((prev) => {
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-50 via-white to-purple-50 p-6">
      <div className="max-w-4xl mx-auto">
        <header className="mb-8">
          <h1 className="text-3xl font-bold text-gray-800">Client Request CRM</h1>
          <p className="text-gray-500 mt-1">Dental clinic — manage client requests</p>
        </header>

        <form onSubmit={handleCreate} className="bg-white rounded-2xl shadow-lg p-6 mb-8 border border-gray-100">
          <h2 className="text-lg font-semibold text-gray-700 mb-4">New Request</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <input
              type="text"
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              placeholder="Client Name"
              className="border border-gray-300 rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-indigo-400 text-gray-800"
            />
            <input
              type="text"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              placeholder="Phone Number"
              className="border border-gray-300 rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-indigo-400 text-gray-800"
            />
            <input
              type="text"
              value={requestText}
              onChange={(e) => setRequestText(e.target.value)}
              placeholder="Request Text"
              className="border border-gray-300 rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:border-indigo-400 text-gray-800"
            />
          </div>
          <button
            type="submit"
            className="mt-4 bg-indigo-600 text-white px-6 py-3 rounded-xl hover:bg-indigo-700 transition font-medium shadow-sm"
          >
            Submit
          </button>
        </form>

        {loading ? (
          <p className="text-gray-500 text-center py-8">Loading requests...</p>
        ) : (
          <div className="space-y-4">
            {requests.length === 0 && (
              <p className="text-gray-400 text-center py-8">No requests yet. Add the first one!</p>
            )}
            {requests.map((req) => (
              <div
                key={req.id}
                className="bg-white rounded-2xl shadow-md border border-gray-100 p-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4"
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-3 mb-1">
                    <h3 className="font-semibold text-gray-800 truncate">{req.client_name}</h3>
                    <span className={`text-xs font-medium px-2.5 py-1 rounded-full border ${statusColors[req.status] || 'bg-gray-100 text-gray-600'}`}>
                      {req.status}
                    </span>
                  </div>
                  <p className="text-sm text-gray-500 truncate">{req.phone_number}</p>
                  <p className="text-gray-700 mt-2 break-words">{req.request_text}</p>
                  {req.reply_text && (
                    <div className="mt-3 p-3 bg-indigo-50 border border-indigo-100 rounded-xl">
                      <p className="text-xs font-semibold text-indigo-600 mb-1">Сгенерированный ответ:</p>
                      <p className="text-sm text-gray-700">{req.reply_text}</p>
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <button
                    onClick={() => handleGenerateReply(req.id)}
                    disabled={generating.has(req.id)}
                    className="bg-indigo-100 text-indigo-700 hover:bg-indigo-200 disabled:opacity-50 disabled:cursor-not-allowed text-sm font-medium px-3 py-2 rounded-xl transition cursor-pointer"
                    title="Сгенерировать ответ"
                  >
                    {generating.has(req.id) ? 'Генерация...' : 'Сгенерировать ответ'}
                  </button>
                  <select
                    value={req.status}
                    onChange={(e) => handleStatusChange(req.id, e.target.value)}
                    className="border border-gray-300 rounded-xl p-2.5 text-sm text-gray-700 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-400"
                  >
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                  <button
                    onClick={() => handleDelete(req.id)}
                    className="text-red-500 hover:text-red-700 font-bold px-3 py-2 rounded-xl hover:bg-red-50 transition cursor-pointer"
                    title="Delete"
                  >
                    ✕
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default App;