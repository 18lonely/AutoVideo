// Mọi template nhận props từ timeline.json (item.props) và thời lượng của item.
export type TemplateProps<P> = {props: P; durationInSeconds: number};
