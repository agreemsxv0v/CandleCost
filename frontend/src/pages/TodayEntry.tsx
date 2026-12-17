import { config } from '../config'
import Today from './Today'
import TodayLive from './TodayLive'

export default function TodayEntry() {
  return config.useMock ? <Today /> : <TodayLive />
}
