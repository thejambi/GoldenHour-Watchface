// Select values are string ints matching the enums in src/c/settings.h.
module.exports = [
  { type: 'heading', defaultValue: 'Golden Hour' },
  { type: 'text', defaultValue: 'A clock wound around the golden spiral. The hands stretch and shrink to follow it.' },
  {
    type: 'section',
    items: [
      {
        type: 'select',
        messageKey: 'Seconds',
        defaultValue: '0',
        label: 'Second hand',
        description: 'Fewer ticks use less battery. When the second hand is hidden, the shaded wedge follows the minute hand.',
        options: [
          { label: 'Every second', value: '0' },
          { label: 'Every 5 seconds', value: '1' },
          { label: 'For 30 seconds after a shake', value: '2' },
          { label: 'Off', value: '3' }
        ]
      },
      {
        type: 'select',
        messageKey: 'Theme',
        capabilities: ['COLOR'],
        defaultValue: '0',
        label: 'Colors',
        options: [
          { label: 'Blueprint', value: '0' },
          { label: 'Midnight', value: '1' },
          { label: 'Oxblood', value: '2' },
          { label: 'Paper', value: '3' },
          { label: 'Golden', value: '4' }
        ]
      },
      {
        type: 'toggle',
        messageKey: 'LightGround',
        capabilities: ['BW'],
        defaultValue: false,
        label: 'Light background'
      },
      { type: 'toggle', messageKey: 'ShowDate', defaultValue: false, label: 'Show date' }
    ]
  },
  { type: 'submit', defaultValue: 'Save' }
];
