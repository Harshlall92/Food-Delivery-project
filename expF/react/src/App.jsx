import { StrictMode, useState } from 'react'
import './App.css'
import { Outlet } from 'react-router'
import Header from './components/Header.jsx'

function App() {
  return (
    <>
      <Header />
      <main>
        <h2>Welcome!</h2>
        <Outlet />
      </main>
    </>
  )

}

export default App
