declare module '*.css';
declare module 'react-dom/client' {
	export const createRoot: (el: Element) => {render: (node: import('react').ReactNode) => void};
}
