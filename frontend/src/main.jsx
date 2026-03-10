import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
      <Toaster position="top-right" toastOptions={{ style: { fontFamily: 'DM Sans', background: '#0B1F3A', color: '#fff', border: '1px solid #1B3A6B' } }} />
    </BrowserRouter>
  </React.StrictMode>
)
