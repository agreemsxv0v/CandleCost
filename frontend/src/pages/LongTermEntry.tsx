import { config } from '../config'
import LongTerm from './LongTerm'
import LongTermLive from './LongTermLive'

export default function LongTermEntry() {
  return config.useMock ? <LongTerm /> : <LongTermLive />
}
