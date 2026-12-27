import React from 'react';

function icon(path) {
  return function Icon({size=18,...props}) {
    return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d={path}/>
    </svg>
  }
}
export const MessageSquareText=icon('M7 17l-4 4V6q0-3 3-3h12q3 0 3 3v8q0 3-3 3zM8 8h8M8 12h5')
export const ShieldCheck=icon('M12 2Q7 5 4 5v6q0 7 8 11 8-4 8-11V5q-3 0-8-3ZM8.5 11.5l2.5 2.5 5-5')
export const LayoutDashboard=icon('M3 3h7v10H3zM14 3h7v6h-7zM3 17h7v4H3zM14 13h7v8h-7z')
export const LogOut=icon('M10 4H5Q3 4 3 6v12q0 2 2 2h5M15 7l5 5-5 5M20 12H9')
export const Languages=icon('M2 6h12M8 3v3M12 6Q10 14 3 17M5 10q2 4 5 5M12 21l5-12 5 12M14 17h6')
export const Plus=icon('M5 12h14M12 5v14')
export const Send=icon('M12 20V4M5 11l7-7 7 7')
export const FileText=icon('M14 2H6Q4 2 4 4v16q0 2 2 2h12q2 0 2-2V8zM14 2v6h6M8 12h8M8 16h6')
export const Folder=icon('M2 7Q2 5 4 5h5l2 2h9q2 0 2 2v9q0 2-2 2H4q-2 0-2-2ZM2 10h20')
export const ChevronRight=icon('M9 6l6 6-6 6')
export const Arrow=icon('M4 12h16m-7-7 7 7-7 7')
export const Upload=icon('M3 15v3q0 2 2 2h14q2 0 2-2v-3M12 15V3M7 8l5-5 5 5')
export const Eye=icon('M2 12Q12-3 22 12Q12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0')
export const EyeOff=icon('M3 3l18 18M9 5q7-2 13 7l-3 4M6 7l-4 5q6 9 14 6M9 10q-1 6 5 5')
export const Copy=icon('M9 9h12v12H9zM15 5V3H3v12h2')
export const ThumbsUp=icon('M7 21H3V10h4zm0-11 5-8q4 0 2 7h5q3 0 2 4l-2 6q-.5 2-3 2H7')
export const ThumbsDown=icon('M7 3H3v11h4zm0 11 5 8q4 0 2-7h5q3 0 2-4l-2-6q-.5-2-3-2H7')
export const Calendar=icon('M3 5h18v16H3zM7 3v4M17 3v4M3 10h18M8 15h3')
export const Search=icon('M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5')
export const LockKeyhole=icon('M5 10h14q1 0 1 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 1-2M8 10V7a4 4 0 0 1 8 0v3M12 14v3')
export const UserRound=icon('M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21q0-7 8-7t8 7')
export const ClipboardList=icon('M9 5H5v16h14V5h-4M9 3h6v4H9zM9 12h6M9 16h4')
export const Sparkles=icon('M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9ZM19 2v6M16 5h6')
export const AlertCircle=icon('M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 7v6m0 4v.1')
export const RefreshCw=icon('M21 10a9 9 0 1 0-2 8M21 4v6h-6')
export const Panel=icon('M3 4h18v16H3zM9 4v16')
export const Close=icon('M6 6l12 12M18 6L6 18')
export const Edit=icon('M5 15 17 3l4 4-12 12-6 2zM14 6l4 4')
export const Pin=icon('M14 3l7 7-3 1-4 4v4l-9-9h4l4-4zM9 15l-6 6')
export const Trash=icon('M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7')
export const Check=icon('M5 12l5 5L20 7')
export const Lines=icon('M4 6h16M4 12h16M4 18h16M10 3v18')

