import type { ReactNode } from 'react'

import styles from './AppShell.module.css'

type AppShellProps = {
  sidebar: ReactNode
  main: ReactNode
}

export function AppShell({ sidebar, main }: AppShellProps) {
  return (
    <div className={styles.shell}>
      <header className={styles.header}>
        <svg className={styles.logo} viewBox="0 0 24 24" aria-hidden="true">
          <path d="M2 6h12v9H2zM14 9h4l3 3v3h-7z" />
          <circle cx="6" cy="17" r="2" />
          <circle cx="17" cy="17" r="2" />
        </svg>
        <h1 className={styles.title}>Truck Weather Router</h1>
      </header>
      <aside className={styles.sidebar} aria-label="Trip planner">
        {sidebar}
      </aside>
      <main className={styles.main}>{main}</main>
    </div>
  )
}
