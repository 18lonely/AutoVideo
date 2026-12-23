import type {PlayerRef} from '@remotion/player';
import {useEffect, useState} from 'react';

/** Giây ở vạch thời gian. Đang phát thì không cập nhật (đỡ vẽ lại mỗi khung), dừng thì theo kịp ngay. */
export const useNow = (player: PlayerRef | null, fps: number) => {
	const [now, setNow] = useState(0);
	const [playing, setPlaying] = useState(false);
	useEffect(() => {
		if (!player) return;
		const read = () => setNow(player.getCurrentFrame() / fps);
		const seek = () => { if (!player.isPlaying()) read(); };
		const play = () => setPlaying(true);
		const pause = () => { setPlaying(false); read(); };
		read();
		player.addEventListener('frameupdate', seek);
		player.addEventListener('play', play);
		player.addEventListener('pause', pause);
		return () => { player.removeEventListener('frameupdate', seek); player.removeEventListener('play', play); player.removeEventListener('pause', pause); };
	}, [player, fps]);
	return {now, playing};
};
