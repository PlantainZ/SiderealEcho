import { Link, Route, Routes } from 'react-router-dom'
import Library from './pages/Library'
import NovelDetail from './pages/NovelDetail'
import Chat from './pages/Chat'

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">SiderealEcho</Link>
        <span className="subtitle">电子书角色扮演 RAG</span>
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Library />} />
          <Route path="/novels/:id" element={<NovelDetail />} />
          <Route path="/conversations/:id" element={<Chat />} />
        </Routes>
      </main>
    </div>
  )
}
