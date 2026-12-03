import { RiskBadge } from '@/components/risk/RiskBadge'
import type { Checkpoint } from '@/types/api'
import { formatDateTime } from '@/utils/format'
import { describeDriver, formatHazardValue } from '@/utils/hazards'

import styles from './CheckpointDetails.module.css'

type CheckpointDetailsProps = {
  routeId: string
  checkpoint: Checkpoint
}

export function CheckpointDetails({ routeId, checkpoint }: CheckpointDetailsProps) {
  const { mile, eta, weather, risk } = checkpoint

  return (
    <div className={styles.details}>
      <p className={styles.title}>
        Route {routeId} · mile {Math.round(mile)}
      </p>
      <p className={styles.eta}>Arrives {formatDateTime(eta)}</p>

      {risk && weather ? (
        <>
          <p className={styles.risk}>
            <RiskBadge level={risk.level} />
            {risk.drivers.length > 0 && (
              <span className={styles.drivers}>{risk.drivers.map(describeDriver).join('; ')}</span>
            )}
          </p>
          <dl className={styles.weather}>
            <dt>Wind</dt>
            <dd>
              {formatHazardValue('wind', weather.wind_mph)}
              <span className={styles.muted}>
                {' '}
                (gusts {formatHazardValue('wind', weather.gust_mph)})
              </span>
            </dd>
            <dt>Rain</dt>
            <dd>{formatHazardValue('rain', weather.rain_in_per_hr)}</dd>
            <dt>Snow</dt>
            <dd>{formatHazardValue('snow', weather.snow_in_per_hr)}</dd>
          </dl>
        </>
      ) : (
        <p className={styles.muted}>No forecast is available for this place and time.</p>
      )}
    </div>
  )
}
