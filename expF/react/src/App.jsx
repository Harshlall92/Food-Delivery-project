import { Outlet } from 'react-router'
import './App.css'
import Header from './components/Header.jsx'

function App() {
  return (
    <>
      <Header />
      <main className="page-content">
        <Outlet />
      </main>
    </>
  )
}

export default App
