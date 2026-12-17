import { config } from '../config'
import { WatchlistMock } from './Watchlist'
import WatchlistLive from './WatchlistLive'

export default function WatchlistEntry() {
  return config.useMock ? <WatchlistMock /> : <WatchlistLive />
}
