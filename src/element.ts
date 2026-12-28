export const element = <K extends keyof HTMLElementTagNameMap>(tag: K, className = '', ...children: (Node | string)[]) => {
  const result = document.createElement(tag);
  result.className = className;
  result.append(...children);
  return result;
};

export const button = (label: string, className: string, onClick: () => void) => {
  const result = element('button', className, label);
  result.type = 'button';
  result.addEventListener('click', onClick);
  return result;
};
